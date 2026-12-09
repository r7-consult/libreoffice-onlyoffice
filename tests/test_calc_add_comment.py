"""Live gate: ApiRange.AddComment anchors on the range top-left (slice 47, MLR-61).

The pinned Calc plugin example_add_comment_in_cell calls ActiveCell.AddComment(text) (one string,
author defaults to the user). The macro recorder emits GetRangeByNumber(r, c).AddComment(text). This
gate proves the host now:
  - returns a real ApiRange from ActiveCell (GetClassType "range", GetValue/GetRow/GetCol work),
  - anchors a multi-cell range note on the range's top-left cell (B2:C3 -> B2),
  - still refuses a duplicate note on an occupied cell,
  - refuses an explicit author (LibreOffice exposes a note author read-only; MLR-61),
  - does all of it as ONE Undo action that reverts cleanly.

Run with the selected office's pyuno Python, a private display, and a packaged OXT installed (hooks off).
The fixture (tests/plugins/calc-add-comment) asserts its own preconditions in-command; a shim or native
failure surfaces as a host "command|error" line, so an API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-add-comment"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
ACTIVE_NOTE = "slice-47 active cell note"
RANGE_NOTE = "slice-47 b2 note"
NEIGHBOR_NOTE = "neighbor note stays"


def _annotations(sheet):
    notes = sheet.getAnnotations()
    out = {}
    for i in range(notes.getCount()):
        note = notes.getByIndex(i)
        pos = note.getPosition()
        out[(pos.Column, pos.Row)] = note.getString()
    return out


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        sheet = controller.getActiveSheet()
        # Seed a neighbour note at E4 (column 4, row 3) and a formula at D4 so nothing outside the
        # intended writes may change.
        e4 = sheet.getCellRangeByName("E4").getCellAddress()
        sheet.getAnnotations().insertNew(e4, NEIGHBOR_NOTE)
        sheet.getCellRangeByName("D4").setFormula("=6*7")
        before = _annotations(sheet)
        assert before == {(4, 3): NEIGHBOR_NOTE}, before
        assert sheet.getCellRangeByName("D4").getFormula() == "=6*7"

        # The fixture reads ActiveCell as D4, so select exactly that single cell first.
        assert controller.select(sheet.getCellRangeByName("D4")), "could not select D4"
        undo = doc.getUndoManager()
        undo.clear()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:]
                      if "command|error" in line or "protocol|denied" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if harness.cell_string(doc, 0, "A1") == "PASSED":
                break
            time.sleep(0.25)
        else:
            raise AssertionError(f"fixture did not reach its final edit: {_annotations(sheet)!r}")

        after = _annotations(sheet)
        # Exactly two notes added (D4 from ActiveCell, B2 from the range top-left), neighbour intact,
        # E4 untouched, and no note leaked to the other cells of B2:C3.
        expected = {(4, 3): NEIGHBOR_NOTE, (3, 3): ACTIVE_NOTE, (1, 1): RANGE_NOTE}
        assert after == expected, json.dumps({str(k): v for k, v in after.items()}, indent=2)
        assert sheet.getCellRangeByName("D4").getFormula() == "=6*7"
        assert harness.cell_string(doc, 0, "B2") == "" and harness.cell_string(doc, 0, "C2") == "", \
            "the range note must not touch the cell values"

        titles = list(undo.getAllUndoActionTitles())
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), titles[0]

        undo.undo()
        restored = _annotations(sheet)
        assert restored == {(4, 3): NEIGHBOR_NOTE}, f"one undo did not restore notes: {restored!r}"
        assert sheet.getCellRangeByName("D4").getFormula() == "=6*7"
        assert harness.cell_string(doc, 0, "A1") == "", "the A1 marker must revert with the command"
    finally:
        _close(doc)
    return {"after": {str(k): v for k, v in after.items()}, "undo_titles": titles}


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
        sys.exit(f"calc_add_comment: FAIL: {err}")
    print("calc_add_comment: PASS")
