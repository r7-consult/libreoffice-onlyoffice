"""Physical Calc gate for the unmodified upstream Add comment button.

Run with the selected office's Python, a private profile containing the OXT,
and private X11 and D-Bus with accessibility enabled. Set PLUGINHOST_PLUGINS_DIR
to the pinned samples and PLUGINHOST_PLUGIN to example_add_comment_in_cell.
"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


PLUGIN = "example_add_comment_in_cell"
NOTE = "Physical plugin comment on D4"
NEIGHBOR_NOTE = "Existing note on C4"


def physical_add_comment(comment):
    import pyatspi as at
    from gi.repository import GLib

    def find(node, roles, predicate, depth=0):
        try:
            role = node.getRoleName()
            # Only controls need to be showing. Their container ancestors may not be.
            if role in roles:
                state = node.getState()
                if state.contains(at.STATE_SHOWING) and predicate(node, state):
                    return node
            if depth < 16 and role not in ("table", "document spreadsheet", "spreadsheet", "table cell"):
                for index in range(min(node.childCount, 120)):
                    result = find(node[index], roles, predicate, depth + 1)
                    if result is not None:
                        return result
        except (GLib.Error, IndexError, NotImplementedError):
            pass
        return None

    def wait_for(probe, description):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            result = probe()
            if result is not None:
                return result
            time.sleep(0.15)
        raise RuntimeError(f"AT-SPI did not expose {description}")

    def click(node):
        x, y, width, height = node.queryComponent().getExtents(at.DESKTOP_COORDS)
        assert min(x, y) >= 0 and min(width, height) > 0, (x, y, width, height)
        xdotool("mousemove", str(x + width // 2), str(y + height // 2), "click", "1")

    def xdotool(*args):
        subprocess.run(["xdotool", *args], check=True, timeout=5)

    def button_in_web_document():
        button = find(
            at.Registry.getDesktop(0), ("push button",),
            lambda node, state: node.name == "Add comment"
            and state.contains(at.STATE_SENSITIVE),
        )
        if button is not None:
            ancestor = button.parent
            while ancestor is not None:
                if ancestor.getRoleName() == "document web":
                    return button, ancestor
                ancestor = ancestor.parent
        return None

    button, web = wait_for(button_in_web_document, "Add comment in a WebKit document")

    def textarea(predicate):
        return find(
            web, ("text", "entry"),
            lambda node, state: state.contains(at.STATE_EDITABLE) and predicate(node, state),
        )

    field = wait_for(lambda: textarea(lambda node, state: True), "the editable comment textarea")
    click(field)
    wait_for(lambda: textarea(lambda node, state: state.contains(at.STATE_FOCUSED)),
             "the focused comment textarea")
    xdotool("key", "--clearmodifiers", "ctrl+a")
    xdotool("type", "--clearmodifiers", comment)
    wait_for(lambda: textarea(lambda node, state: node.queryText().getText(0, -1) == comment),
             f"the textarea containing {comment!r}")
    click(button)


def submit(harness, comment):
    from test_stage15 import system_command

    mark = harness.log_mark()
    system_command(os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3"), "-I",
                   str(Path(__file__).resolve()), "--physical-add-comment", comment, timeout=45)
    commands = harness.wait_for_new_log(
        mark, lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ), timeout=12,
    )
    assert len(commands) == 1, f"Expected one fresh Add comment result: {commands!r}"
    return commands[0]


def exercise(harness, office, doc, snapshot_path):
    from test_calc_active_comment import annotations
    from test_upstream_datepicker import calc_key, store_ods_copy

    controller = doc.getCurrentController()
    sheet = controller.getActiveSheet()
    target = sheet.getCellRangeByName("D4")
    neighbor = sheet.getCellRangeByName("C4")
    target.setFormula("=13+29")
    neighbor.setValue(19.25)
    sheet.getAnnotations().insertNew(neighbor.getCellAddress(), NEIGHBOR_NOTE)

    def contents():
        return tuple((cell.getFormula(), cell.getValue()) for cell in (target, neighbor))

    before_contents = contents()
    assert before_contents[0] == ("=13+29", 42) and before_contents[1][1] == 19.25, before_contents
    before_notes = annotations(sheet)
    assert set(before_notes) == {(2, 3)} and before_notes[(2, 3)][0] == NEIGHBOR_NOTE, before_notes
    assert controller.select(neighbor), "Could not select C4"
    assert controller.getSelection().getRangeAddress() == neighbor.getRangeAddress()
    undo = doc.getUndoManager()
    undo.clear()

    mark = harness.log_mark()
    harness.show_sidebar_deck(office, controller.getFrame())
    handshakes = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=14,
    )
    assert handshakes, "No fresh Add comment plugin handshake"

    refused = submit(harness, "Replacement comment must be refused")
    assert "|command|error|" in refused and "already has a comment" in refused, refused
    assert annotations(sheet) == before_notes, "Rejected command changed the notes"
    assert contents() == before_contents, contents()
    assert not undo.isUndoPossible() and not undo.isRedoPossible(), undo.getAllUndoActionTitles()
    print(f"Existing C4 comment refused: {refused}", flush=True)

    assert controller.select(target), "Could not select D4"
    assert controller.getSelection().getRangeAddress() == target.getRangeAddress()
    command = submit(harness, NOTE)
    assert "|command|ok|" in command, command
    after_notes = annotations(sheet)
    assert set(after_notes) == {(2, 3), (3, 3)}, after_notes
    assert after_notes[(3, 3)][0] == NOTE, after_notes
    assert after_notes[(2, 3)] == before_notes[(2, 3)], after_notes
    assert contents() == before_contents, contents()
    titles = undo.getAllUndoActionTitles()
    assert len(titles) == 1, titles

    store_ods_copy(office, doc, snapshot_path)

    calc_key("ctrl+z")
    deadline = time.monotonic() + 8
    while undo.isUndoPossible() and time.monotonic() < deadline:
        time.sleep(0.15)
    restored_notes = annotations(sheet)
    assert restored_notes == before_notes, restored_notes
    assert contents() == before_contents, contents()
    assert not undo.isUndoPossible(), undo.getAllUndoActionTitles()
    print(f"Physical Ctrl+Z restored original C4/D4 notes and contents: {command}", flush=True)


def verify_reopened(doc, snapshot_url):
    from test_calc_active_comment import annotations

    assert doc.getURL() == snapshot_url, (doc.getURL(), snapshot_url)
    sheet = doc.Sheets[0]
    notes = {position: text for position, (text, _) in annotations(sheet).items()}
    assert notes == {(2, 3): NEIGHBOR_NOTE, (3, 3): NOTE}, notes
    target = sheet.getCellRangeByName("D4")
    neighbor = sheet.getCellRangeByName("C4")
    values = (target.getFormula(), target.getValue(), neighbor.getValue())
    assert values == ("=13+29", 42, 19.25), values
    return f"{snapshot_url} contains C4={NEIGHBOR_NOTE!r}, D4={NOTE!r}, and D4/C4 contents {values}"


def run():
    import harness
    from test_upstream_datepicker import open_calc_via_ipc

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for fresh command assertions"
    with tempfile.TemporaryDirectory(prefix="pluginhost-calc-comment-") as directory:
        snapshot_path = Path(directory).resolve() / "calc-comment.ods"
        with harness.checked_office(timeout=30) as office:
            doc = open_calc_via_ipc(harness, office)
            try:
                exercise(harness, office, doc, snapshot_path)
            finally:
                doc.setModified(False)
                doc.close(True)
            reopened = open_calc_via_ipc(harness, office, snapshot_path)
            try:
                assert reopened != doc, "The original Calc model was reused"
                evidence = verify_reopened(reopened, snapshot_path.as_uri())
            finally:
                reopened.setModified(False)
                reopened.close(True)
    print(f"PASS Add comment, physical Ctrl+Z, and ODS reopen: {evidence}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--physical-add-comment":
        physical_add_comment(sys.argv[2])
    elif len(sys.argv) == 1:
        run()
    else:
        sys.exit(f"Unexpected arguments: {sys.argv[1:]}")
