"""Gate: executeMethod("PasteHtml", [html]) inserts formatted HTML into Writer, as one Undo.

Upstream plugins paste generated HTML: html/scripts/code.js:77, highlightcode (highlight.js:643),
ocr (ocr.js:404), zotero (paste-html.js:52) and the AI library (library.js:439). The host had no
branch, so the call threw "method not supported".

The fix inserts through an in-memory SequenceInputStream, never the system clipboard (item 14's
nested g_main_loop_run crash comes from gtk_clipboard_wait_*). The assertions read the document
back through UNO: the inserted text, the bold character weight on the run, and that a single Undo
restores the seed text.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paste-html"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed "
BOLD = 150.0


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _runs(doc):
    """Every text portion in the body as (text, CharWeight)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        portions = paragraph.createEnumeration()
        while portions.hasMoreElements():
            portion = portions.nextElement()
            try:
                weight = portion.getPropertyValue("CharWeight")
            except Exception:  # noqa: BLE001 - non-text portions (tables, etc.)
                continue
            out.append((portion.getString(), float(weight)))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        cursor = doc.getCurrentController().getViewCursor()
        cursor.gotoEnd(False)
        doc.getUndoManager().clear()
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = __import__("time").time() + 45
        body = ""
        while __import__("time").time() < deadline:
            body = doc.getText().getString()
            if "Hello" in body:
                break
            __import__("time").sleep(0.25)
        runs = _runs(doc)
        titles = doc.getUndoManager().getAllUndoActionTitles()
        doc.getUndoManager().undo()
        after_undo = doc.getText().getString()
        report = {"body": body, "runs": runs, "undoTitles": titles, "afterUndo": after_undo}
    finally:
        _close(doc)

    bold = [(t, w) for t, w in report["runs"] if t.strip() == "Hello"]
    failures = []
    if "Hello world" not in report["body"]:
        failures.append("inserted text missing")
    if not bold:
        failures.append("bold run not found")
    elif bold[0][1] < BOLD:
        failures.append(f"CharWeight {bold[0][1]} < {BOLD}")
    if report["afterUndo"] != SEED:
        failures.append(f"one Undo did not restore seed: {report['afterUndo']!r}")
    if failures:
        raise RuntimeError(f"PasteHtml failed: {failures}: {json.dumps(report, indent=2, default=str)}")
    return {"body": report["body"], "bold": bold[0], "undoTitles": len(report["undoTitles"])}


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
        sys.exit(f"paste_html: FAIL: {err}")
    print("paste_html: PASS")
