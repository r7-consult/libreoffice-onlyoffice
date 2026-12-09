"""Gate: ApiWorksheet.GetRangeByNumber writes the exact cell, and a "close" script runs before closing.

Real plugins build their edit from the active cell and send it through
`Asc.plugin.executeCommand("close", script)`:
  - num2word  (scripts/num2word.js:123-128): GetActiveCell -> GetRow/GetCol -> GetRangeByNumber(row+1,col)
  - fixer     (scripts/fixer.js:84-91):      GetRangeByNumber(row,col) and (row,col+1), then repeats rows
  - symboltable                              same active-cell -> GetRangeByNumber write shape
Before this slice both halves were missing: GetRangeByNumber did not exist, and the `close`
branch threw its script away, so the panel closed with no document change.

Upstream bases are deliberately inconsistent and must stay that way (MLR-58):
GetRangeByNumber(r, c) is ZERO-based (apiBuilder.js:9749 -> Workbook.js:19247 stores the numbers
verbatim), while ApiRange.GetRow()/GetCol() are 1-based (apiBuilder.js:10991,11006). With the
active cell A1 that makes GetRangeByNumber(row, col) = B2 and GetRangeByNumber(row+1, col) = B3.
A host that added one would write B3/B4/C3 and fail on the exact addresses below.

The `"@"` text format fixer also applies is NOT supported: the native op accepts only the seven
pinned date codes (MLR-32), and the fixture asserts that refusal instead of pretending fixer runs
end to end. symboltable also still needs SetFontName, so it is not claimed either.

The fixture proves every shim precondition in-command; the Python gate then reads the document
through UNO and requires B2/B3/C2 exactly, C3 untouched, one Undo action, and one undo() restoring
the seed. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-range-by-number"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = {
    "B2": "b2-seed",
    "B3": "b3-seed",
    "C2": "c2-seed",
    "C3": "c3-untouched",
}


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _snapshot(doc):
    return {address: harness.cell_string(doc, 0, address) for address in ("B2", "B3", "C2", "C3")}


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        for address, value in SEED.items():
            sheet.getCellRangeByName(address).setString(value)
        controller = doc.getCurrentController()
        # The plugin addresses relative to the ACTIVE CELL; A1 keeps the expected cells at B2/B3/C2.
        assert controller.select(sheet.getCellRangeByName("A1")), "could not select A1"
        assert _snapshot(doc) == SEED, "seed did not land"
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:]
                      if "command|error" in line or "protocol|denied" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if harness.cell_string(doc, 0, "B2") == "RBCELL":
                break
            time.sleep(0.25)
        else:
            raise AssertionError(f"close script did not land: {_snapshot(doc)!r}")

        after = _snapshot(doc)
        undo = doc.getUndoManager()
        titles = list(undo.getAllUndoActionTitles())
        report = {
            "after": after,
            "undo_titles": titles,
        }
        # Exact addresses: a one-row/one-column base error changes these cells.
        assert after == {
            "B2": "RBCELL",
            "B3": "RBNEXT",
            "C2": "RBCOL",
            "C3": SEED["C3"],
        }, f"GetRangeByNumber wrote wrong cells: {json.dumps(report, indent=2)}"
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"
        undo.undo()
        report["restored"] = _snapshot(doc)
        assert report["restored"] == SEED, f"one undo did not restore the seed: {json.dumps(report, indent=2)}"
    finally:
        _close(doc)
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
        sys.exit(f"calc_range_by_number: FAIL: {err}")
    print("calc_range_by_number: PASS")
