"""Gate: ApiRange.SetNumberFormat("@") applies Calc's text format (fixer's blocking member, MLR-60).

fixer's currency script (scripts/fixer.js:84-91) writes, per key, from the active cell:
    oSheet.GetRangeByNumber(row, col).SetValue(key);
    oSheet.GetRangeByNumber(row, col + 1).SetNumberFormat("@");   // text format BEFORE the rate
    oSheet.GetRangeByNumber(row, col + 1).SetValue(rate);
    ++row;
into one raw script sent through Asc.plugin.executeCommand("close", script). Before this slice the
native op accepted only the seven pinned date codes (MLR-32), so the SetNumberFormat("@") line threw
and fixer's whole command aborted. This gate proves the text format applied to a real Calc cell.

The fixture asserts its shim preconditions in-command (SetNumberFormat("@") returns true and reads back
as "@", "0.00" is refused with /unsupported number format code/, a non-string is a TypeError). The
Python side reads the document through UNO and requires, on the active cell A1:
  1. C2/C3 hold the rates as text          -> GetRangeByNumber targeting and SetValue held.
  2. C2/C3 stored FormatString == "@"       -> a real text-format write, not an accepted no-op.
  3. B2/B3 carry the keys and keep General  -> the format did not leak to the key column.
  4. D2 keeps its seed and its format       -> a neighbour outside the write is untouched.
  5. exactly one Undo action                -> the whole close script is one physical edit.
  6. one undo() restores every seeded value/format -> the edit reverts cleanly.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-number-format-text"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
KEYS = ["EUR", "USD"]
RATES = ["1.2345", "0.9876"]
GENERAL = "General"
SEED = {
    "B2": "b2-seed",
    "B3": "b3-seed",
    "C2": "c2-seed",
    "C3": "c3-seed",
    "D2": "d2-seed",
}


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
    return doc.getNumberFormats().getByKey(key).getPropertyValue("FormatString")


def _state(doc):
    addresses = ("B2", "B3", "C2", "C3", "D2")
    return {
        "text": {a: harness.cell_string(doc, 0, a) for a in addresses},
        "fmt": {a: _format_code(doc, a) for a in addresses},
    }


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        for address, value in SEED.items():
            sheet.getCellRangeByName(address).setString(value)
        controller = doc.getCurrentController()
        assert controller.select(sheet.getCellRangeByName("A1")), "could not select A1"
        before = _state(doc)
        assert before["text"] == SEED, f"seed did not land: {json.dumps(before, indent=2)}"
        # The rate cells start in General; the write must move only them to "@".
        assert before["fmt"]["C2"] == GENERAL and before["fmt"]["C3"] == GENERAL, \
            f"rate cells did not start General: {json.dumps(before['fmt'], indent=2)}"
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
            if harness.cell_string(doc, 0, "C3") == RATES[1]:
                break
            time.sleep(0.25)
        else:
            raise AssertionError(f"fixer close script did not land: {_state(doc)!r}")

        after = _state(doc)
        undo = doc.getUndoManager()
        titles = list(undo.getAllUndoActionTitles())
        report = {"before": before, "after": after, "undo_titles": titles}
        # Values landed in the fixer shape: key in col, rate one column over, per row.
        assert after["text"]["B2"] == KEYS[0] and after["text"]["B3"] == KEYS[1], \
            f"keys wrong: {json.dumps(after['text'], indent=2)}"
        assert after["text"]["C2"] == RATES[0] and after["text"]["C3"] == RATES[1], \
            f"rates wrong: {json.dumps(after['text'], indent=2)}"
        # The real format change: C2/C3 stored as "@" text, not General.
        assert after["fmt"]["C2"] == "@" and after["fmt"]["C3"] == "@", \
            f"text format not applied: {json.dumps(after['fmt'], indent=2)}"
        # No leak: key column and the untouched neighbour keep General/seed.
        assert after["fmt"]["B2"] == GENERAL and after["fmt"]["B3"] == GENERAL, \
            f"format leaked to key column: {json.dumps(after['fmt'], indent=2)}"
        assert after["text"]["D2"] == SEED["D2"] and after["fmt"]["D2"] == GENERAL, \
            f"neighbour changed: {json.dumps(after, indent=2)}"
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"
        undo.undo()
        report["restored"] = _state(doc)
        assert report["restored"] == before, \
            f"one undo did not restore values+formats: {json.dumps(report, indent=2)}"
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
        sys.exit(f"calc_number_format_text: FAIL: {err}")
    print("calc_number_format_text: PASS")
