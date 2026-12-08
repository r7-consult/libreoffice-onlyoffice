"""Gate: ApiDocument.GetAllParagraphs() / GetCurrentParagraph() on a live Writer document.

Upstream `ApiDocumentContent.GetAllParagraphs()` (word/apiBuilder.js:6978) returns every paragraph
of the document content as `ApiParagraph[]`; `GetCurrentParagraph()` (:7080) returns the paragraph
the cursor is in, or null. The host shim had neither, though 15-17 corpus plugins call them (zotero,
mendeley, marinamoji, numbered-equation). `writer.currentParagraph` is the new native read.

Hooks-off build: a plugin's own reads are not observable through UNO. The fixture therefore asserts
every read in-command (array length, order, equality with GetElement(i), and that the current
paragraph under a BETA->GAMMA selection is BETA) and only then appends the marker to the current
paragraph. The gate proves through UNO:
  1. the marker landed in "BETA"    -> the current paragraph was BETA and every read passed;
  2. all three paragraphs survived -> reads did not add/reorder/rewrite paragraphs;
  3. exactly one Undo action       -> the reads opened no Undo context.
An API reply is never accepted as proof.

Table containment is pinned separately (paragraph 2 after a table is still yielded by the body
enumeration); the table itself is not a paragraph, and a cursor in a table cell answers null.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paragraph-list"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
PARAGRAPH_BREAK = 0  # com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _body_paragraphs(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001 - non-text block such as a table
            continue
    return out


def _cursor_inside(text, paragraph, offset):
    cursor = text.createTextCursorByRange(paragraph.getStart())
    cursor.goRight(offset, False)
    return cursor


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        cursor = text.createTextCursor()
        text.insertString(cursor, "ALPHA", False)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        text.insertString(cursor, "BETA", False)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        text.insertString(cursor, "GAMMA", False)

        paragraphs = _body_paragraphs(doc)
        if len(paragraphs) != 3:
            raise RuntimeError(f"seed produced {len(paragraphs)} paragraphs, expected 3")
        # Selection from inside "BETA" to inside "GAMMA": upstream's current paragraph is the one
        # the selection STARTS in, so this must answer BETA, not GAMMA.
        start = _cursor_inside(text, paragraphs[1], 2)
        end = _cursor_inside(text, paragraphs[2], 2)
        select = text.createTextCursorByRange(start)
        select.gotoRange(end, True)
        controller = doc.getCurrentController()
        if not controller.select(select):
            raise RuntimeError("Writer did not select the BETA->GAMMA span")
        doc.getUndoManager().clear()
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
            "paragraphs": [p.getString() for p in _body_paragraphs(doc)],
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
            "errors": [l for l in harness.read_log_lines()[mark:] if "command|error" in l],
        }
    finally:
        _close(doc)

    failures = []
    if MARKER not in report["body"]:
        failures.append(f"read assertions did not pass (marker {MARKER!r} absent from "
                        f"{report['body']!r}); command errors: {report['errors']!r}")
    if report["paragraphs"] != ["ALPHA", "BETA" + MARKER, "GAMMA"]:
        failures.append(f"paragraphs changed by the read: {report['paragraphs']!r}")
    if len(report["titles"]) != 1:
        failures.append(f"expected exactly one Undo action (the marker edit), got {report['titles']!r}")
    if failures:
        raise RuntimeError("paragraph_list failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"paragraphs": report["paragraphs"], "undoTitles": len(report["titles"])}


def _table_pass(office):
    """No plugin: the native contract a fixture cannot express.

    A text table is NOT a paragraph (the body enumeration must not yield it), and the paragraphs
    around it are still enumerated and still ordered. Also pins the containment rule `writer.currentParagraph`
    uses -- the last paragraph whose start is at or before the caret -- across a table boundary, so a
    caret at the end of the document maps to the paragraph AFTER the table, not to a stale index.
    """
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        cursor = text.createTextCursor()
        text.insertString(cursor, "before", False)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        table = doc.createInstance("com.sun.star.text.TextTable")
        table.initialize(1, 1)
        text.insertTextContent(cursor, table, False)
        table.getCellByName("A1").setString("cell")
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        text.insertString(cursor, "after", False)
        paragraphs = _body_paragraphs(doc)
        texts = [p.getString() for p in paragraphs]
        if texts[0] != "before" or texts[-1] != "after":
            raise RuntimeError(f"table fixture paragraphs {texts!r} must start 'before' and end 'after'")
        if any(t == "cell" for t in texts):
            raise RuntimeError(f"the table's cell text leaked into the paragraph list: {texts!r}")
        # The containment rule used by writer.currentParagraph, replicated with the same XTextRangeCompare
        # calls: the current paragraph at the very end is the LAST listed paragraph ("after").
        body = text
        import uno  # python-uno (ships with the LibreOffice python)
        compare = body.queryInterface(
            uno.getTypeByName("com.sun.star.text.XTextRangeCompare"))
        controller = doc.getCurrentController()
        view = controller.getViewCursor()
        view.gotoEnd(False)
        caret = view.getStart()
        found = None
        for i, p in enumerate(paragraphs):
            if compare.compareRegionStarts(p.getStart(), caret) >= 0:
                found = i
        if found is None or paragraphs[found].getString() != "after":
            raise RuntimeError(
                f"caret at end maps to paragraph {found!r} ({texts!r}), expected the last one 'after'")
        doc.setModified(False)
        return {"paragraphs": texts, "currentParagraphAtEnd": found}
    finally:
        _close(doc)


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"table": _table_pass(office), "writer": _writer_pass(office)}
    print(json.dumps(results, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"paragraph_list: FAIL: {err}")
    print("paragraph_list: PASS")
