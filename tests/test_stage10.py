"""Stage 10 gate (draft): renderer-vs-resource failure classification on a normal load.

Pass:
  - a fresh Writer document with the hello deck shown reaches `webhost|loaded`
    without any `webhost|load-failed` line (a healthy page load must not be
    misclassified as a failure) and without any `renderer_failed` /
    `webhost|process-terminated` line (no renderer crash);
  - UNO still responds after the web view attached (`doc.getText().getString()`).

Bad-resource trigger search: no navigation or subresource-fetch command exists
to reuse. src/command_engine.cxx has no URL/navigate/fetch commands (only the
QuickJS watchdog), and tests/plugins/hello/code.js loads only local mapped
resources (index.html + code.js under the `hello.plugin.invalid` mapping set by
src/host_service.cxx:77). hello/index.html contains no external <link>/<img>/
fetch either, so the optional bad-resource sub-case is intentionally omitted:
there is no page-controlled way to trigger `webhost|load-failed` from the
fixture without modifying src/ or the plugin, which this task forbids.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    results = {}
    doc = None
    try:
        doc = office.new_document("writer")
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        loaded = harness.wait_for_new_log(
            mark, lambda l: "|webhost|loaded" in l, timeout=30)
        if not loaded:
            raise RuntimeError("no webhost|loaded line for the hello plugin page")

        lines = harness.read_log_lines()[mark:]
        results["loadedLine"] = loaded[-1]
        results["loadFailedLines"] = [l for l in lines if "|webhost|load-failed|" in l]
        results["rendererFailedLines"] = [l for l in lines if "renderer_failed" in l]
        results["processTerminatedLines"] = [l for l in lines
                                             if "|webhost|process-terminated" in l]

        # UNO must still respond through the URP bridge after the web view attached.
        results["unoResponsive"] = doc.getText().getString() == ""
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()

    print(json.dumps(results, indent=2))
    return all([results.get("loadedLine"),
                not results.get("loadFailedLines"),
                not results.get("rendererFailedLines"),
                not results.get("processTerminatedLines"),
                results.get("unoResponsive")])


if __name__ == "__main__":
    result = run()
    print("stage10:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
