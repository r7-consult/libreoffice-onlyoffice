"""Gate: `Api.GetSelection` + `ApiRange.GetAddress` answer on the real Calc sheet.

The AI helper library (`ai/scripts/helpers/helpers.js:4531`) calls
`selection.GetAddress(true, true, "xlA1", false)`; Serbian Text Converter
(`serbian-text-converter/code.js:348`) and the Salesforce dist call `GetAddress(false, false)`
(and `"xlA1"`). Upstream `cell/apiBuilder.js:11382` formats the range bounds as an xlA1 string, and
`:1227` defines `Api.GetSelection = function () { return this.GetActiveSheet().GetSelection(); }`.
The shim implemented both over the existing `calc.rangeBounds` / `calc.selection` reads but no gate
proved them on a real document yet.

Hooks-off build: the fixture (tests/plugins/calc-getaddress) asserts every precondition in-command
(single cell, absolute, rectangle, whole-column, whole-row, the Address property, the live selection
address, and the xlR1C1 refusal) and throws on the first mismatch. The Python side then reads the
document through UNO:
  1. A1 is "PASSED"        -> every in-command address assertion held.
  2. C3 still holds SEED   -> the selection was read, never rewritten by the address getters.
  3. B1 / C1 / D1 intact   -> the read-only fixture never touched the seeded neighbours.
  4. exactly one Undo      -> the only edit is the single marker write, not a pile of stray contexts.
An API reply is never accepted as proof.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-getaddress"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
SEED_C3 = "seed-c3-value"
NEIGHBOURS = {"B1": "left-b1", "C1": "mid-c1", "D1": "right-d1"}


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
        # Seed the neighbours the read-only fixture must leave intact, plus the selected cell.
        for address, value in NEIGHBOURS.items():
            sheet.getCellRangeByName(address).setString(value)
        sheet.getCellRangeByName("C3").setString(SEED_C3)
        # Select a single cell (C3); the fixture's Api.GetSelection().GetAddress() must answer "C3".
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
            "C3": harness.cell_string(doc, 0, "C3"),
            "neighbours": {address: harness.cell_string(doc, 0, address) for address in NEIGHBOURS},
            "undo_titles": list(doc.getUndoManager().getAllUndoActionTitles()),
        }
    finally:
        _close(doc)

    ok = (
        report.get("A1") == MARKER
        and report.get("C3") == SEED_C3
        and report.get("neighbours") == NEIGHBOURS
        and len(report.get("undo_titles", [])) == 1
    )
    if not ok:
        raise RuntimeError(f"Calc GetAddress gate failed: {json.dumps(report, indent=2)}")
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
        sys.exit(f"calc_getaddress: FAIL: {err}")
    print("calc_getaddress: PASS")
