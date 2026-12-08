"""Hooks-off Calc regression for omitted cells in a ragged SetValue matrix.

Run with the selected LibreOffice Python, a private display, an isolated
PLUGINHOST_PROFILE_DIR with the packaged OXT installed, and PLUGINHOST_LOG.
Pass --cell-limit to verify the native 256-supplied-cell cap.
Pass --at-limit to verify that exactly 256 supplied cells can be written and undone.
"""

import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time


PLUGIN = "calc-ragged-write"
WRITES = {
    "A1": 11, "A2": 21, "A4": 41, "A5": 51, "B5": 52,
}
WRITE_COMMAND = """
        Api.GetActiveSheet().GetRange("A1:C5").SetValue(
            [[11, "=1+2", "", 14], [21], [], [41, null], [51, 52]]
        );
"""
CELL_LIMIT_COMMAND = """
        const rows = Array.from({length: 255}, () => [1]);
        rows.push([1, 2]);
        try {
            Api.GetActiveSheet().GetRange("A10:B265").SetValue(rows);
        } catch (error) {
            if (error.message !== "ragged range exceeds 256 cells") {
                throw error;
            }
            return;
        }
        throw new Error("Expected ragged range to refuse 257 supplied cells");
"""
AT_LIMIT_COMMAND = """
        const rows = [[], [1, 2], ...Array.from({length: 254}, () => [3])];
        Api.GetActiveSheet().GetRange("A10:B265").SetValue(rows);
"""


def write_plugin(root, command):
    plugin = root / PLUGIN
    plugin.mkdir()
    config = {
        "guid": "asc.{DB15BC9F-FB36-4B08-A504-8442AD0343B6}",
        "name": "Calc ragged write",
        "version": "0.1.0",
        "isVisual": True,
        "isSystem": False,
        "hostPermissions": ["document.read", "document.edit"],
        "variations": [{"url": "index.html", "description": "Calc ragged write fixture"}],
    }
    (plugin / "config.json").write_text(json.dumps(config), encoding="utf-8")
    (plugin / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Calc ragged write</title>'
        '<script src="code.js"></script>\n', encoding="utf-8",
    )
    (plugin / "code.js").write_text(
        """Asc.plugin.init = function () {
    return Asc.plugin.callCommand(function () {
""" + command + """    }, false, false);
};
""", encoding="utf-8",
    )


def run_command(harness, office, frame):
    mark = harness.log_mark()
    harness.show_sidebar_deck(office, frame)
    commands = harness.wait_for_new_log(
        mark, lambda line: line.split("|", 4)[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ),
        timeout=14,
    )
    assert len(commands) == 1 and commands[0].split("|")[1:4] == ["command", "ok", PLUGIN], commands


def exercise_cell_limit(harness, office, doc):
    controller = doc.getCurrentController()
    frame = controller.getFrame()
    frame.activate()
    block = controller.getActiveSheet().getCellRangeByName("A10:B265")
    blank = (("", ""),) * 256
    assert block.getFormulaArray() == blank, "Expected A10:B265 to start blank"
    undo = doc.getUndoManager()
    undo.clear()
    run_command(harness, office, frame)
    actual = block.getFormulaArray()
    changes = [(row, values) for row, values in enumerate(actual, 10) if values != ("", "")]
    assert actual == blank, f"Refused A10:B265 write changed {len(changes)} rows: {changes[:5]}"
    assert not undo.isUndoPossible() and not undo.isRedoPossible(), (
        undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles(),
    )


def check_shortcut(undo, contents, assert_contents, key, phase, wanted, undo_redo):
    from test_upstream_datepicker import calc_key

    calc_key(key)
    deadline = time.monotonic() + 8
    while True:
        availability = (undo.isUndoPossible(), undo.isRedoPossible())
        actual = contents()
        if availability == undo_redo and actual == wanted:
            return
        if time.monotonic() >= deadline:
            assert_contents(phase, wanted, actual)
            raise AssertionError(f"{phase}: expected Undo/Redo {undo_redo}, got {availability}")
        time.sleep(0.15)


def check_write_history(undo, contents, assert_contents, before, expected):
    assert_contents("after SetValue", expected, contents())
    assert len(undo.getAllUndoActionTitles()) == 1, undo.getAllUndoActionTitles()
    check_shortcut(undo, contents, assert_contents, "ctrl+z", "after Undo", before, (False, True))
    check_shortcut(undo, contents, assert_contents, "ctrl+y", "after Redo", expected, (True, False))


def exercise_at_limit(harness, office, doc):
    controller = doc.getCurrentController()
    frame = controller.getFrame()
    frame.activate()
    block = controller.getActiveSheet().getCellRangeByName("A10:B265")
    blank = (("", ""),) * 256
    before = (blank, blank)
    expected = (
        (("", ""), (1, 2)) + ((3, ""),) * 254,
        (("", ""), ("1", "2")) + (("3", ""),) * 254,
    )

    def contents():
        return block.getDataArray(), block.getFormulaArray()

    def assert_contents(phase, wanted, actual):
        for label, wanted_rows, actual_rows in zip(("data", "formulas"), wanted, actual):
            assert len(actual_rows) == len(wanted_rows), (phase, label, len(actual_rows))
            for row, (want, got) in enumerate(zip(wanted_rows, actual_rows), 10):
                assert got == want, f"{phase}: A{row}:B{row} {label}: expected {want!r}, got {got!r}"

    assert_contents("before SetValue", before, contents())
    undo = doc.getUndoManager()
    undo.clear()
    run_command(harness, office, frame)
    check_write_history(undo, contents, assert_contents, before, expected)


def exercise(harness, office, doc):
    controller = doc.getCurrentController()
    frame = controller.getFrame()
    frame.activate()
    sheet = controller.getActiveSheet()
    cells = {
        address: sheet.getCellRangeByName(address)
        for row in range(1, 7)
        for col in "ABCD"
        for address in (f"{col}{row}",)
    }
    cells["A1"].setFormula("=2+3")
    cells["C1"].setFormula("=3+4")
    cells["B2"].setFormula("=13+29")
    cells["C2"].setValue(19.25)
    cells["A3"].setString("empty input row")
    cells["B3"].setFormula("=4*5")
    cells["C3"].setValue(8.5)
    cells["B4"].setFormula("=5+6")
    cells["C4"].setString("short row")
    cells["C5"].setFormula("=6*7")
    cells["D1"].setString("neighbor beyond target width")
    cells["D2"].setString("=1+2")
    cells["A6"].setValue(99)

    def contents():
        return {
            address: (cell.getType().value, cell.getFormula(), cell.getString(), cell.getValue())
            for address, cell in cells.items()
        }

    before = contents()
    assert before["B2"] == ("FORMULA", "=13+29", "42", 42), before["B2"]
    assert before["D2"][0] == "TEXT" and before["D2"][2] == "=1+2", before["D2"]
    expected = before | {
        address: ("VALUE", str(value), str(value), value)
        for address, value in WRITES.items()
    } | {
        "B1": before["D2"],  # Compare Calc's own formula representation of literal text.
        "C1": ("EMPTY", "", "", 0),
        "B4": ("EMPTY", "", "", 0),
    }

    def assert_contents(phase, wanted, actual):
        differences = {
            address: {"before": before[address], "expected": wanted[address], "actual": state}
            for address, state in actual.items()
            if state != wanted[address]
        }
        assert not differences, f"{phase}: Calc cell state differs: {differences}"

    undo = doc.getUndoManager()
    undo.clear()

    run_command(harness, office, frame)
    check_write_history(undo, contents, assert_contents, before, expected)


def run(cell_limit, at_limit):
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for fresh command assertions"

    import harness
    from com.sun.star.uno import Exception as UnoException
    from test_upstream_datepicker import open_calc_via_ipc

    if cell_limit:
        command, check, outcome = CELL_LIMIT_COMMAND, exercise_cell_limit, "cell limit and unchanged cells"
    elif at_limit:
        command, check, outcome = AT_LIMIT_COMMAND, exercise_at_limit, "256 supplied cells, Undo and Redo"
    else:
        command, check, outcome = WRITE_COMMAND, exercise, "ragged Calc write, Undo and Redo"

    with TemporaryDirectory(prefix="pluginhost-ragged-") as root:
        write_plugin(Path(root), command)
        os.environ["PLUGINHOST_PLUGINS_DIR"] = root
        os.environ["PLUGINHOST_PLUGIN"] = PLUGIN
        with harness.checked_office() as office:
            try:
                doc = open_calc_via_ipc(harness, office)
                try:
                    check(harness, office, doc)
                except BaseException:
                    with suppress(Exception):
                        doc.setModified(False)
                    raise
                else:
                    doc.setModified(False)
            except UnoException as error:
                raise RuntimeError(f"Calc UNO operation failed: {error}") from error
    print(f"PASS {outcome} and clean shutdown", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    limits = parser.add_mutually_exclusive_group()
    limits.add_argument("--cell-limit", action="store_true")
    limits.add_argument("--at-limit", action="store_true")
    options = parser.parse_args()
    run(options.cell_limit, options.at_limit)
