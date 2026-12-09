"""Hooks-off Calc note regression, run with the selected office's pyuno Python.

Use a private display and an isolated PLUGINHOST_PROFILE_DIR with the packaged
OXT installed. Set LO_PROGRAM, PLUGINHOST_PORT and PLUGINHOST_LOG. The script
generates the plugin and sets PLUGINHOST_PLUGINS_DIR and PLUGINHOST_PLUGIN.
Run with --ambiguous to exercise refusal of a discontiguous selection separately.
"""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time


PLUGIN = "calc-comment-rollback"
THROW = "task 20 throw after adding sentinel"

ROLLBACK_COMMANDS = """
    try {
        await Asc.plugin.callCommand(function () {
            globalThis.capturedCell = Api.GetActiveSheet().ActiveCell;
            globalThis.capturedCell.AddComment("sentinel");
            throw new Error("task 20 throw after adding sentinel");
        }, false, false);
    } catch (error) {
        // Now issue a distinct call against the handle from the failed command.
        await Asc.plugin.callCommand(function () {
            globalThis.capturedCell.AddComment("stale handle must be refused");
        }, false, false).catch(function () {});
    }
"""

AMBIGUOUS_COMMAND = """
    await Asc.plugin.callCommand(function () {
        Api.GetActiveSheet().ActiveCell.AddComment("ambiguous selection must be refused");
    }, false, false).catch(function () {});
"""


def write_plugin(root, ambiguous):
    plugin = root / PLUGIN
    plugin.mkdir()
    config = {
        "guid": "asc.{2DF1F702-BE46-41D6-BB4F-E56087AEF41D}",
        "name": "Calc comment rollback",
        "version": "0.1.0",
        "isVisual": True,
        "isSystem": False,
        "hostPermissions": ["document.read", "document.edit"],
        "variations": [{"url": "index.html", "description": "Calc comment refusal fixture"}],
    }
    (plugin / "config.json").write_text(json.dumps(config), encoding="utf-8")
    (plugin / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Calc comment rollback</title>'
        '<script src="code.js"></script>\n', encoding="utf-8",
    )
    commands = AMBIGUOUS_COMMAND if ambiguous else ROLLBACK_COMMANDS
    (plugin / "code.js").write_text(
        "Asc.plugin.init = async function () {\n" + commands + "};\n", encoding="utf-8",
    )


def check_commands(harness, mark, expected):
    deadline = time.monotonic() + 14
    while True:
        commands = [
            line for line in harness.read_log_lines()[mark:]
            if line.split("|", 4)[1:4] in (
                ["command", "ok", PLUGIN], ["command", "error", PLUGIN],
                ["command", "timeout", PLUGIN],
            )
        ]
        if len(commands) >= len(expected) or time.monotonic() >= deadline:
            break
        time.sleep(0.15)
    assert len(commands) == len(expected), (expected, commands)
    for line, error in zip(commands, expected):
        assert f"|command|error|{PLUGIN}|" in line and error in line.split("|", 4)[4], line
    return commands


def exercise(harness, office, doc, ambiguous):
    from test_calc_active_comment import NOTE_TEXT, annotations, insert_annotation

    controller = doc.getCurrentController()
    frame = controller.getFrame()
    frame.activate()
    sheet = controller.getActiveSheet()
    target = sheet.getCellRangeByName("E4" if ambiguous else "D4")
    neighbor = sheet.getCellRangeByName("C4")
    target.setFormula("=13+29")
    neighbor.setValue(19.25)

    def contents():
        return tuple((cell.getFormula(), cell.getValue()) for cell in (target, neighbor))

    before_contents = contents()
    assert before_contents[0] == ("=13+29", 42) and before_contents[1][1] == 19.25, before_contents
    undo = doc.getUndoManager()
    undo.clear()
    assert controller.select(neighbor)
    insert_annotation(office, frame)
    before_notes = annotations(sheet)
    assert set(before_notes) == {(2, 3)} and before_notes[(2, 3)][0] == NOTE_TEXT, before_notes
    prior_titles = undo.getAllUndoActionTitles()
    assert len(prior_titles) == 1 and not undo.isRedoPossible(), prior_titles

    if ambiguous:
        areas = (neighbor.getRangeAddress(), target.getRangeAddress())  # C4 and E4
        selected = doc.createInstance("com.sun.star.sheet.SheetCellRanges")
        for area in areas:
            selected.addRangeAddress(area, False)
        assert controller.select(selected)
        actual = controller.getSelection().getRangeAddresses()
        assert len(actual) == 2 and all(area in actual for area in areas), actual
    else:
        assert controller.select(target)
        assert controller.getSelection().getRangeAddress() == target.getRangeAddress()
    mark = harness.log_mark()
    harness.show_sidebar_deck(office, frame)
    handshakes = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=14,
    )
    assert handshakes, "No fresh Calc comment fixture handshake"
    expected = ("selection must be a single rectangular cell range",) if ambiguous else (THROW, "from a different command")
    commands = check_commands(harness, mark, expected)

    assert annotations(sheet) == before_notes, annotations(sheet)
    assert contents() == before_contents, contents()
    assert undo.getAllUndoActionTitles() == prior_titles, undo.getAllUndoActionTitles()
    assert not undo.isRedoPossible(), undo.getAllRedoActionTitles()
    undo.undo()
    assert annotations(sheet) == {}, annotations(sheet)
    assert contents() == before_contents, contents()
    assert not undo.isUndoPossible(), undo.getAllUndoActionTitles()
    for result in commands:
        print(f"PASS notes, cell contents and prior Undo preserved: {result}", flush=True)


def run(ambiguous):
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for fresh command assertions"

    import harness
    from test_upstream_datepicker import open_calc_via_ipc

    with TemporaryDirectory(prefix="pluginhost-comment-") as root:
        write_plugin(Path(root), ambiguous)
        os.environ["PLUGINHOST_PLUGINS_DIR"] = root
        os.environ["PLUGINHOST_PLUGIN"] = PLUGIN
        with harness.checked_office() as office:
            doc = open_calc_via_ipc(harness, office)
            try:
                exercise(harness, office, doc, ambiguous)
            finally:
                doc.setModified(False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ambiguous", action="store_true", help="test discontiguous selection refusal")
    run(parser.parse_args().ambiguous)
