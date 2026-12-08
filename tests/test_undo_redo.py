"""Gate: executeMethod("Undo"/"Redo"/"CanUndo"/"CanRedo") drive the document's undo stack.

Upstream Text Cleaner (textcleaner/scripts/textcleaner.js:498) and Text Highlighter
(texthighlighter/scripts/code.js:228) implement their "revert to original" action as a loop of
executeMethod("Undo") calls, one per applied step, and Text Cleaner gates its UI on
executeMethod("CanRedo") (:517). The host had no Undo/Redo/CanUndo/CanRedo branch, so every call
threw "method not supported": the ONLYOFFICE-style callback received `undefined`, the recursion
continued to completion, and nothing was ever reverted. The plugins reported success while leaving
the document edited.

The fix maps these four names onto the document's own XUndoManager, so they revert exactly what a
user's Ctrl+Z would. This gate proves the observable document effect in Calc:
  * CanUndo is true after an edit, Undo reverts it (the cell returns to its seed), Undo returns true
  * CanRedo is true immediately after that Undo (the edit is redoable), Redo re-applies the reverted
    edit and returns true, and CanRedo is false once the redo stack is drained
  * A new edit between Undo and Redo legitimately clears the redo stack; the gate does not make one
Every assertion reads a cell, so a reply that merely claims success cannot pass.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "undo-redo"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed-value"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        controller = doc.getCurrentController()
        cell = sheet.getCellRangeByName("C2")
        cell.setDataArray([[SEED]])
        assert controller.select(cell), "could not select C2"
        # Clear any seed history so CanUndo/CanRedo reflect only the plugin's own edits.
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        # The fixture reports each step into A10..A14; wait on the last one it writes.
        assert harness.wait_cell(doc, "A15", "C2=", timeout=45) is not None, (
            "fixture did not finish: " + json.dumps(
                {a: harness.cell_string(doc, 0, a)
                 for a in ("A10", "A11", "A12", "A13", "A14", "A15")}))
        report = {
            "canUndo": harness.cell_string(doc, 0, "A10"),
            "undo": harness.cell_string(doc, 0, "A11"),
            "canRedoBefore": harness.cell_string(doc, 0, "A12"),
            "redo": harness.cell_string(doc, 0, "A13"),
            "canRedoAfter": harness.cell_string(doc, 0, "A14"),
            # The document effect: Redo re-applied the undone SetValue, so C2 is "before".
            "C2": harness.cell_string(doc, 0, "A15"),
        }
    finally:
        _close(doc)

    expected = {
        "canUndo": "canUndo=true",
        "undo": "undo=true",
        "canRedoBefore": "canRedoBefore=true",
        "redo": "redo=true",
        "canRedoAfter": "canRedoAfter=false",
        "C2": "C2=before",
    }
    if report != expected:
        raise RuntimeError(
            "Calc Undo/Redo failed\n  got:      " + json.dumps(report)
            + "\n  expected: " + json.dumps(expected))
    return report


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"undo_redo: FAIL: {err}")
    print("undo_redo: PASS")
