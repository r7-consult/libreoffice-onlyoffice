"""Stage 10b gate: a resource load failure must classify as a resource failure, not a renderer failure.

Stage 10 (tests/test_stage10.py) proves a healthy page is not misclassified as a failure. This gate
proves the opposite direction, on a real bad load.

Trigger: the fixture `tests/plugins/bad-resource` declares its only variation as `missing.html`, a
path that does not exist in the folder. `config.json`'s variation URL is used verbatim
(``src/plugin_config.cxx`` loadPluginConfig) and is only required to be non-empty, so the host
navigates a *main-frame* document that the `pluginhost` scheme cannot resolve. `onUriSchemeRequest`
finishes it with `G_IO_ERROR_NOT_FOUND` (``src/webhost_linux.cxx``), WebKit emits `load-failed` for
the main frame, and `onLoadFailed` runs. A failed *sub*resource would only log a console message and
emit no host signal, so the fixture deliberately fails the top-level document.

The bounded recovery spends its budget (`src/load_state.hxx` kLoadsPerUrl), `applyLoadAction(Failed)`
emits `webhost|recovery-exhausted` and calls `reportFailure()`. Before the fix that reach
`HostService::markFailed`, which logged `webhost|renderer_failed` -- wrong: a missing resource is not
a renderer crash.

Pass:
  - `webhost|load-failed` is emitted for the missing resource;
  - `webhost|recovery-exhausted` is emitted (the budget was spent);
  - `webhost|resource-failed` is emitted -- the failure is classified as a resource failure;
  - NO `webhost|renderer_failed` line appears -- a resource failure is not a renderer failure;
  - UNO still responds after the failure.

Runs on a release build; no PH_TEST_HOOKS needed.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "bad-resource"


def run():
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    results = {}
    with harness.checked_office(timeout=30) as office:
        doc = None
        try:
            mark = harness.log_mark()
            doc = office.new_document("calc")
            frame = doc.getCurrentController().getFrame()
            frame.activate()
            # The bad-resource package's only variation is missing.html; showing the deck makes the
            # panel attach a session and navigate to it, so the main-frame load fails after recovery.
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            harness.wait_for_new_log(
                mark, lambda l: f"|webhost|created|{PLUGIN}|" in l, timeout=30)
            exhausted = harness.wait_for_new_log(
                mark, lambda l: "|webhost|recovery-exhausted" in l or "|webhost|renderer_failed" in l,
                timeout=40)
            lines = harness.read_log_lines()[mark:]
            results["createdLines"] = [l for l in lines if f"|webhost|created|{PLUGIN}|" in l]
            results["loadFailedLines"] = [l for l in lines if "|webhost|load-failed|" in l]
            results["exhaustedLines"] = [l for l in lines if "|webhost|recovery-exhausted" in l]
            results["resourceFailedLines"] = [l for l in lines if "|webhost|resource-failed" in l]
            results["rendererFailedLines"] = [l for l in lines if "|webhost|renderer_failed" in l]
            results["processTerminatedLines"] = [l for l in lines
                                                 if "|webhost|process-terminated" in l]
            results["unoResponsive"] = doc.getSheets().getCount() >= 1
            results["sawOutcome"] = bool(exhausted)
        finally:
            if doc is not None:
                try:
                    doc.setModified(False)
                    doc.close(True)
                except Exception:  # noqa: BLE001 - best effort during teardown
                    pass

    print(json.dumps(results, indent=2))
    return bool(results.get("loadFailedLines")
                and results.get("exhaustedLines")
                and results.get("resourceFailedLines")
                and not results.get("rendererFailedLines")
                and results.get("unoResponsive"))


if __name__ == "__main__":
    ok = run()
    print("stage10b:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
