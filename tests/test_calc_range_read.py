"""Gate: the Calc range read/write surface (`ApiWorksheet`/`ApiRange`) acts on the real sheet.

Date Picker (`datepicker/scripts/code.js:818,846,855,865,876`), Serbian Text Converter
(`:313,315,317,331,339`), Zhipu (`zhipu/scripts/main.js:220`) and the AI helper library
(`ai/scripts/helpers/helpers.js:5751`) build a range from the active sheet, read typed values,
iterate it, clear a cell, and apply a date number format. Those members were implemented in the
shim but still marked TODO in `docs/API_COVERAGE.csv` because no gate proved them on a real
document. This gate is that proof.

Hooks-off build: the fixture asserts every precondition in-command (sheet name, rectangle vs bare
value, row-major visit, Clear leaving neighbours alone, a date code applying and a non-date code
refused) and throws on the first mismatch. The >256-cell ForEach refusal is deliberately NOT in
this fixture: the native bridge throws a C++ exception that aborts the command uncatchably, and the
guard is already unit-tested at tests/test_api_shim.js:215. The Python side then reads the document
through UNO:
  1. A1 is "PASSED"       -> every in-command assertion held.
  2. B2 is "visited"      -> ForEach handed back a live ApiRange that wrote through SetValue.
  3. C3 is empty, C2 == 12 -> Clear() emptied exactly the target cell.
  4. D4's NumberFormat key -> a real format change, and the stored code is recorded (MLR-9).
  5. Exactly one Undo     -> the whole sequence is one physical edit, not a pile of stray contexts.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-range-read"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
SEED = [["b2", 12], ["b3", "c3"]]


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _format_code(doc, address):
    """The stored format string for one cell, read through the document's number-format table."""
    cell = harness.sheet(doc).getCellRangeByName(address)
    key = cell.getPropertyValue("NumberFormat")
    formats = doc.getNumberFormats()
    return formats.getByKey(key).getPropertyValue("FormatString")


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        controller = doc.getCurrentController()
        # B2:C3 holds two rows so the rectangle read has a real shape; C3 is cleared by the fixture.
        sheet.getCellRangeByName("B2:C3").setDataArray(SEED)
        # D4 needs a value for a date format to be meaningful.
        sheet.getCellRangeByName("D4").setValue(45000)
        assert controller.select(sheet.getCellRangeByName("A1")), "could not select A1"
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        while time.time() < deadline:
            if harness.cell_string(doc, 0, "A1") == MARKER:
                break
            time.sleep(0.25)

        code = _format_code(doc, "D4")
        report = {
            "A1": harness.cell_string(doc, 0, "A1"),
            "A2": harness.cell_string(doc, 0, "A2"),
            "B2": harness.cell_string(doc, 0, "B2"),
            "C2": harness.cell_string(doc, 0, "C2"),
            "C3": harness.cell_string(doc, 0, "C3"),
            "D4_format": code,
            "undo_titles": list(doc.getUndoManager().getAllUndoActionTitles()),
        }
    finally:
        _close(doc)

    ok = (
        report.get("A1") == MARKER
        and report.get("B2") == "visited"
        and report.get("C2") == "12"
        and report.get("C3") == ""
        and report.get("D4_format", "").upper().replace(" ", "") == "YYYY-MM-DD"
        and len(report.get("undo_titles", [])) == 1
    )
    if not ok:
        raise RuntimeError(f"Calc range gate failed: {json.dumps(report, indent=2)}")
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
        sys.exit(f"calc_range_read: FAIL: {err}")
    print("calc_range_read: PASS")
