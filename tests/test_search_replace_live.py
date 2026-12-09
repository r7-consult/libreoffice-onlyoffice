"""Gate: `ApiDocument.SearchAndReplace()` replaces on a real Writer document (M1104, MLR-33).

Plugins (textcleaner, zhipu, the AI helper library) call `document.SearchAndReplace({searchString,
replaceString, matchCase})` to rewrite a whole document in one step. The shim
(`extension/js/api_shim.js:460`) and the native bridge (`src/api_bridge.cxx:1145`) implement it over
UNO `XReplaceable.replaceAll` with `SearchRegularExpression=false` and `SearchCaseSensitive=true`,
but `docs/API_COVERAGE.csv` M1104 was still TODO and only argument validation was unit-tested
(`tests/test_api_shim.js:309`). This gate is the real-document proof.

Hooks-off build: there is no LogTest reply, so the fixture asserts every step in-command (the
literal replace, the case-sensitive miss editing nothing) and throws on any mismatch, then appends
the marker "PASSED". This gate then reads the document through UNO:
  1. "PASSED" is in the body   -> every in-command assertion held.
  2. "Grace Hopper" present    -> the replacement string landed in the document.
  3. "Ada Lovelace" absent     -> the search string is gone, not duplicated.
  4. "ZZZ" absent              -> the case-sensitive miss ("ada" vs "Ada") edited nothing.
  5. exactly one Undo action   -> the whole sequence is one physical edit.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "search-replace-live"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
SEED = "Ada Lovelace 12 St James Square"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        cursor = text.createTextCursor()
        text.insertString(cursor, SEED, False)
        doc.getUndoManager().clear()

        # Put the caret at the end so an append lands after the seeded paragraph.
        view = doc.getCurrentController().getViewCursor()
        view.gotoEnd(False)
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        body = ""
        while time.time() < deadline:
            body = text.getString()
            if MARKER in body:
                break
            time.sleep(0.25)

        report = {
            "body": body,
            "undo_titles": list(doc.getUndoManager().getAllUndoActionTitles()),
            "errors": [l for l in harness.read_log_lines()[mark:] if "command|error" in l],
        }
    finally:
        _close(doc)

    failures = []
    if MARKER not in report["body"]:
        failures.append(f"in-command assertions did not pass (marker {MARKER!r} absent from "
                        f"{report['body']!r}); command errors: {report['errors']!r}")
    if "Grace Hopper" not in report["body"]:
        failures.append(f"replacement 'Grace Hopper' missing from {report['body']!r}")
    if "Ada Lovelace" in report["body"]:
        failures.append(f"search string 'Ada Lovelace' still present in {report['body']!r}")
    if "ZZZ" in report["body"]:
        failures.append(f"the case-sensitive miss ('ada') edited the body: {report['body']!r}")
    if len(report["undo_titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {report['undo_titles']!r}")
    if failures:
        raise RuntimeError("search_replace_live failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": report["body"], "undoTitles": len(report["undo_titles"])}


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"writer": _writer_pass(office)}
    print(json.dumps(results, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"search_replace_live: FAIL: {err}")
    print("search_replace_live: PASS")
