"""Gate: Asc.plugin.attachEditorEvent("onTargetPositionChanged", fn) fires on real Calc selection changes.

Upstream plugins subscribe to editor selection changes and then re-read the selection inside the
handler: Quick Translator (plugin.js:818) and Originality (selection-watcher.js:63-64) both ignore
the event payload, and Text Highlighter uses onSelectionChanged. The host used to drop the
attachEditorEvent message, so those plugins never saw a selection change and nothing happened.

The fixture counts delivered events and writes "events=<n>" into A1 through callCommand. The gate
moves the Calc selection across two different cells and requires at least two deliveries.

Timing matters: Calc broadcasts a selection change on a coalescing timer (measured ~4 s), not
synchronously with the select() call, and it runs on the main thread. A tight URP poll loop starves
that main loop and delays the flush, so the gate sleeps untouched between moves and only reads the
document after the flush has had time to run. Delivery is therefore proven by the observable cell,
not by the API reply.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "target-position"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _count(doc):
    """The delivered-event counter the fixture writes to A1, or None before the first event."""
    value = harness.cell_string(doc, 0, "A1")
    if not value or not value.startswith("events="):
        return None
    try:
        return int(value.split("=", 1)[1])
    except ValueError:
        return None


def _wait_count(doc, minimum, timeout=45):
    """Sparse poll: each read is a URP round trip, so keep the interval wide enough to let the
    main thread run its selection-change timer."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        n = _count(doc)
        if n is not None and n >= minimum:
            return n
        time.sleep(2.0)
    return _count(doc)


def _select(doc, sheet, address):
    assert doc.getCurrentController().select(sheet.getCellRangeByName(address)), \
        f"could not select {address}"


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        sheet.getCellRangeByName("B2").setString("first")
        sheet.getCellRangeByName("B3").setString("second")
        controller = doc.getCurrentController()
        _select(doc, sheet, "B2")
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"
        attached = harness.wait_for_new_log(
            mark, lambda line: "|protocol|attachEditorEvent|" in line
            and line.endswith("|onTargetPositionChanged"), timeout=15)
        assert attached, f"attachEditorEvent not received: {harness.read_log_lines()[mark:][-10:]!r}"

        # Two distinct selection moves, each followed by an untouched sleep so the main-thread
        # coalescing timer can flush the event to the page before the next round trip.
        _select(doc, sheet, "B2")
        time.sleep(5)
        _select(doc, sheet, "C5")
        time.sleep(5)
        final = _wait_count(doc, 2)
        report = {"events": final}
        if final is None or final < 2:
            raise RuntimeError(
                f"onTargetPositionChanged delivery failed: {json.dumps(report)}; "
                f"log {[l for l in harness.read_log_lines()[mark:] if 'selection' in l][-6:]!r}")
        return report
    finally:
        _close(doc)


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
        sys.exit(f"target_position: FAIL: {err}")
    print("target_position: PASS")
