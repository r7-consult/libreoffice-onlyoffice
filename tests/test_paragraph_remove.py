"""Gate: live paragraph element removal (slice 21) on a real Writer document.

Slice 21 adds `ApiParagraph.RemoveElement(nPos)` and `RemoveAllElements()` over two native ops
(`writer.removeChild`, `writer.clearParagraphChildren`) that empty the text of the paragraph's
run-like portions. Upstream (word/apiBuilder.js:11359/:11380) removes content and then
`CorrectContent()` re-adds one empty run, so the paragraph keeps at least one element; the measured
Writer counterpart of that is exactly an empty portion, which this gate pins.

Hooks-off build: there is no LogTest reply, so the fixture asserts every step in-command (seed runs,
the post-clear single empty run, the rebuilt text, a refused index editing nothing) and throws on any
mismatch, then appends the marker "PASSED". This gate proves, through UNO:
  1. the marker is present            -> every in-command assertion passed;
  2. the body is "CDPASSED"           -> RemoveAllElements cleared, the runs were rebuilt and
     RemoveElement(0) removed "XY", with the CD portion still bold;
  3. exactly one Undo action         -> the whole rebuild is one physical edit, no stray context.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paragraph-remove"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body text portion as (string, CharWeight)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                out.append((portion.getString(), float(portion.getPropertyValue("CharWeight"))))
            except Exception:  # noqa: BLE001 - non-text portions
                continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        # Two portions: "AB" plain, "CD" bold so Writer keeps the boundary at the caret insertion.
        cursor = text.createTextCursor()
        text.insertString(cursor, "AB", False)
        text.insertString(cursor, "CD", False)
        cursor.gotoStart(False)
        cursor.goRight(2, False)
        cursor.goRight(2, True)
        cursor.setPropertyValue("CharWeight", 150.0)
        doc.getUndoManager().clear()

        # Put the caret at the end so the plugin can append after rebuilding.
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
            "portions": _portions(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
            "errors": [l for l in harness.read_log_lines()[mark:] if "command|error" in l],
        }
    finally:
        _close(doc)

    failures = []
    if MARKER not in report["body"]:
        failures.append(f"in-command assertions did not pass (marker {MARKER!r} absent from "
                        f"{report['body']!r}); command errors: {report['errors']!r}")
    if report["body"] != "CD" + MARKER:
        failures.append(f"body {report['body']!r} != 'CDPASSED' (removal/rebuild went wrong)")
    cd = [p for p in report["portions"] if p[0].startswith("CD")]
    if not cd:
        failures.append(f"'CD' portion missing from {report['portions']!r}")
    elif abs(cd[0][1] - 150.0) > 0.01:
        failures.append(f"'CD' CharWeight {cd[0][1]} != 150 (rebuilt run lost its bold)")
    # RemoveAllElements cleared the original paragraph and RemoveElement(0) removed the rebuilt "XY"
    # run, leaving one bold "CD" portion; the appended marker merges into that same portion (Writer
    # coalesces adjacent same-format text), so the body is exactly "CDPASSED" in one bold run.
    if len(report["portions"]) != 1:
        failures.append(f"expected one remaining portion, got {report['portions']!r}")
    if len(report["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {report['titles']!r}")
    if failures:
        raise RuntimeError("paragraph_remove failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": report["body"], "portions": report["portions"],
            "undoTitles": len(report["titles"])}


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
        sys.exit(f"paragraph_remove: FAIL: {err}")
    print("paragraph_remove: PASS")
