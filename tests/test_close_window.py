"""Gate: executeMethod("CloseWindow") hides the plugin panel in a Calc session.

Upstream plugins call executeMethod("CloseWindow") to hide their panel. The host previously
routed that method to document_bridge.cxx and failed with "method not supported: CloseWindow".
The page runtime must instead use the existing executeCommand("close") path and report a truthy
result to the callback.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "close-window"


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
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        value = harness.wait_cell(doc, "A10", "closewindow=")
        close = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|close|{PLUGIN}|" in line, timeout=30)
        report = {
            "A10": value,
            "close": close,
        }
    finally:
        _close(doc)

    if report.get("A10") != "closewindow=true" or not report.get("close"):
        raise RuntimeError(f"Calc CloseWindow failed: {json.dumps(report, indent=2)}")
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
        sys.exit(f"close_window: FAIL: {err}")
    print("close_window: PASS")
