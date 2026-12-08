"""Gate: `ApiWorksheet.GetActiveCell` returns the really selected Calc cell.

Date Picker, Icons, Pixabay, Random Cat and Serbian Text Converter call
`Api.GetActiveSheet().GetActiveCell()` and then treat the result as an ApiRange
(`GetValue`, `GetClassType`). The shim implemented `GetActiveCell` on top of the existing
`calc.activeCell` native op, which returns the single selected cell as [col, row, title].
No gate proved it on a real document yet.

Hooks-off build: the fixture (tests/plugins/calc-active-cell) asserts every precondition
in-command — the active cell is a range, it reads the seeded C3 value, an argument is refused —
and throws on the first mismatch. A shim or native failure then shows up as a host.log
"command|error" line and the marker never appears. The Python side reads the document through
UNO:
  1. A1 is "PASSED" -> every in-command assertion held on the selected cell.
  2. exactly one Undo -> GetActiveCell + the single marker write is one physical edit.
An API reply is never accepted as proof.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-active-cell"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
SEED = "seed-c3-value"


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
        sheet = harness.sheet(doc)
        controller = doc.getCurrentController()
        # C3 is the active cell the fixture reads; A1 is where it reports success.
        sheet.getCellRangeByName("C3").setString(SEED)
        assert controller.select(sheet.getCellRangeByName("C3")), "could not select C3"
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        assert harness.wait_cell(doc, "A1", MARKER, timeout=45, exact=True) == MARKER, (
            f"marker missing; log tail: {harness.read_log_lines()[mark:][-8:]!r}"
        )

        report = {
            "A1": harness.cell_string(doc, 0, "A1"),
            "undo_titles": list(doc.getUndoManager().getAllUndoActionTitles()),
        }
    finally:
        _close(doc)

    ok = report.get("A1") == MARKER and len(report.get("undo_titles", [])) == 1
    if not ok:
        raise RuntimeError(f"Calc active cell gate failed: {json.dumps(report, indent=2)}")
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
        sys.exit(f"calc_active_cell: FAIL: {err}")
    print("calc_active_cell: PASS")
