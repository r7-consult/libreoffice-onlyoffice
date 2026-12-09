"""Gate: the handshake delivers the selected text for a variation with initDataType == "text".

ONLYOFFICE sets the `init` payload from the variation's initDataType (common/plugins.js:1298):
"text" -> the current selection, "none"/"" -> "". The host used to hardcode `init.data = ""`, so
the pinned num2word plugin (config.json initDataType:"text", EditorsSupport:["cell"]) always got ""
and wrote "zero" instead of the words for the selected number.

The fixture reproduces num2word's write shape: init(text) stores the payload and writes the spelled
word one row below the active cell (GetRangeByNumber(row+1, col) = B3 with A1 active). The gate seeds
A1="12", B1="neighbor", B3="seed", selects A1, arms the deck, and asserts through UNO that B3 became
"twelve" (not "zero"), B1/A1 are untouched, exactly one Undo restores B3, and the value is right.

On the promoted OXT (negative control) the handshake still sends "", so B3 receives "zero" and this
gate fails, proving it measures the fix.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "init-data-text"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _snapshot(doc):
    return {a: harness.cell_string(doc, 0, a) for a in ("A1", "B1", "B3")}


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        sheet.getCellRangeByName("A1").setString("12")
        sheet.getCellRangeByName("B1").setString("neighbor")
        sheet.getCellRangeByName("B3").setString("seed")
        controller = doc.getCurrentController()
        assert controller.select(sheet.getCellRangeByName("A1")), "could not select A1"
        seed = _snapshot(doc)
        assert seed == {"A1": "12", "B1": "neighbor", "B3": "seed"}, f"seed did not land: {seed!r}"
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
            if harness.cell_string(doc, 0, "B3") == "twelve":
                break
            time.sleep(0.25)

        after = _snapshot(doc)
        undo = doc.getUndoManager()
        titles = list(undo.getAllUndoActionTitles())
        report = {"after": after, "undo_titles": titles}
        assert after["B3"] == "twelve", (
            "init(text) did not deliver the selection: B3=%r (expected 'twelve'; 'zero' means the "
            "handshake still sent \"\") -- %s" % (after["B3"], json.dumps(report, indent=2)))
        assert after["B1"] == "neighbor", f"neighbour B1 changed: {after['B1']!r}"
        assert after["A1"] == "12", f"source A1 changed: {after['A1']!r}"
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"
        undo.undo()
        restored = _snapshot(doc)
        report["restored"] = restored
        assert restored == seed, f"one undo did not restore the seed: {json.dumps(report, indent=2)}"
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
        sys.exit(f"init_data_text: FAIL: {err}")
    print("init_data_text: PASS")
