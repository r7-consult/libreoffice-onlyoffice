"""Gate: ApiRange.SetFontName applies a real cell font (symboltable's last missing member, MLR-59).

symboltable's cell branch (scripts/symboltable.js:512-520) builds one raw script from the active cell:
    oSheet.GetRangeByNumber(row, col).SetFontName(font);
    oSheet.GetRangeByNumber(row, col).SetValue(text);
and runs it through Asc.plugin.executeCommand("close", script). GetRangeByNumber and the close channel
landed in slice 44 (MLR-58); SetFontName was the only member left, so the plugin produced text but never
the chosen symbol font. This gate proves the font change on the real document.

Upstream SetFontName (cell/apiBuilder.js:11923) sets the range's font family and returns true; a protected
sheet throws "Cannot modify protected sheet". The host maps it to the cell's CharFontName through the same
single-cell guards as SetNumberFormat (MLR-59), so a protected sheet is refused and a non-string/empty name
throws TypeError in the shim before any native call.

The fixture asserts its shim preconditions in-command; the Python side reads the document through UNO:
  1. B2 holds the text            -> GetRangeByNumber targeting and SetValue held.
  2. B2 CharFontName == the font  -> a real cell font change, not just a reply.
  3. C2 keeps the seed font       -> the change did not leak to a neighbour.
  4. exactly one Undo             -> font + value are one physical edit.
  5. one undo() restores both text and font -> the edit reverts cleanly.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-set-font-name"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
FONT = "Liberation Mono"
TEXT = "FONTCELL"
SEED_FONT = "Liberation Serif"
SEED = {"B2": "b2-seed", "C2": "c2-seed"}


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _font(doc, address):
    cell = harness.sheet(doc).getCellRangeByName(address)
    return cell.getPropertyValue("CharFontName")


def _state(doc):
    return {
        "B2": harness.cell_string(doc, 0, "B2"),
        "B2_font": _font(doc, "B2"),
        "C2": harness.cell_string(doc, 0, "C2"),
        "C2_font": _font(doc, "C2"),
    }


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        for address, value in SEED.items():
            cell = sheet.getCellRangeByName(address)
            cell.setString(value)
            cell.setPropertyValue("CharFontName", SEED_FONT)
        controller = doc.getCurrentController()
        assert controller.select(sheet.getCellRangeByName("A1")), "could not select A1"
        before = _state(doc)
        assert before == {"B2": "b2-seed", "B2_font": SEED_FONT, "C2": "c2-seed", "C2_font": SEED_FONT}, \
            f"seed did not land: {json.dumps(before, indent=2)}"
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
            if harness.cell_string(doc, 0, "B2") == TEXT:
                break
            time.sleep(0.25)
        else:
            raise AssertionError(f"SetFontName close script did not land: {_state(doc)!r}")

        after = _state(doc)
        undo = doc.getUndoManager()
        titles = list(undo.getAllUndoActionTitles())
        report = {"before": before, "after": after, "undo_titles": titles}
        assert after["B2"] == TEXT, f"B2 text = {after['B2']!r}"
        assert after["B2_font"] == FONT, f"B2 font = {after['B2_font']!r}, expected {FONT!r}"
        assert after["C2"] == SEED["C2"] and after["C2_font"] == SEED_FONT, \
            f"neighbour changed: {json.dumps(after, indent=2)}"
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"
        undo.undo()
        report["restored"] = _state(doc)
        assert report["restored"] == before, f"one undo did not restore text+font: {json.dumps(report, indent=2)}"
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
        sys.exit(f"calc_set_font_name: FAIL: {err}")
    print("calc_set_font_name: PASS")
