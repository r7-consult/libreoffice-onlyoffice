"""Prove ApiParagraph.Select() moves the live Writer selection onto that paragraph.

`ApiParagraph.prototype.Select` (upstream word/apiBuilder.js:12847) does
`RemoveSelection(); Paragraph.SelectAll(); Document_SetThisElementCurrent()`: it moves the document
selection to cover the whole paragraph and makes it current. It is NOT an edit and must add no Undo
action. The new native `writer.selectParagraph(index)` maps this onto
`XSelectionSupplier.select(paragraphRange)`.

Hooks-off build: the fixture asserts every read in-command and then appends "PASSED" to the last
paragraph as the single observable edit. The gate proves through UNO:
  1. the view selection now covers paragraph 1 ("BRAVO")     -> Select moved the selection;
  2. ALPHA / BRAVO / CHARLIE survive, and paragraph 2 ends with PASSED -> the marker landed;
  3. exactly one Undo action                                 -> Select itself opened no Undo context.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402
import uno  # noqa: E402

PLUGIN = "paragraph-select"
SEED_TEXT = ("ALPHA", "BRAVO", "CHARLIE")
SEED = "\n".join(SEED_TEXT)
MARKER = "PASSED"


def _body_paragraphs(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001 - non-text block such as a table
            continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        # `setString("A\nB")` inserts LINE breaks, not paragraph breaks. Build three real
        # paragraphs with insertControlCharacter(PARAGRAPH_BREAK).
        text_cursor = body.createTextCursor()
        body.insertString(text_cursor, SEED_TEXT[0], False)
        for text in SEED_TEXT[1:]:
            body.insertControlCharacter(text_cursor, PARAGRAPH_BREAK, False)
            body.insertString(text_cursor, text, False)
        paragraphs = _body_paragraphs(doc)
        if len(paragraphs) != 3:
            raise RuntimeError(f"seed produced {len(paragraphs)} paragraphs, expected 3")
        # Caret inside paragraph 0 ("ALPHA"), so the selection clearly starts away from paragraph 1.
        caret = body.createTextCursorByRange(paragraphs[0].getStart())
        caret.goRight(2, False)
        controller = doc.getCurrentController()
        if not controller.select(caret):
            raise RuntimeError("Writer did not place the caret inside ALPHA")
        undo = doc.getUndoManager()
        undo.clear()

        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if body.getString() == SEED + MARKER and undo.isUndoPossible():
                break
            time.sleep(0.25)

        # Writer exposes the view selection as com.sun.star.text.TextRanges (SwXTextRanges), an
        # XIndexAccess of XTextRange -- not a single XTextRange. Read the covered text via the first
        # range so a multi-paragraph selection would still be observable.
        ranges = controller.getSelection().queryInterface(
            uno.getTypeByName("com.sun.star.container.XIndexAccess")
        )
        if ranges is None or ranges.getCount() == 0:
            raise RuntimeError("Writer selection is empty after ApiParagraph.Select()")
        selection = ranges.getByIndex(0).queryInterface(
            uno.getTypeByName("com.sun.star.text.XTextRange")
        ).getString()
        body_text = body.getString()
        paragraphs = [p.getString() for p in _body_paragraphs(doc)]
        titles = undo.getAllUndoActionTitles()
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]

        assert selection == "BRAVO", f"selection.getSelection()={selection!r}, expected 'BRAVO'"
        assert "ALPHA" in body_text and "BRAVO" in body_text and "CHARLIE" in body_text, \
            f"paragraph text lost: {body_text!r}"
        assert paragraphs[2].endswith(MARKER), f"last paragraph {paragraphs[2]!r} missing marker"
        assert len(titles) == 1, f"Expected exactly one Undo action (the marker edit), got {titles!r}"
        assert not errors, f"Unexpected command error: {errors!r}"
        return {"selection": selection, "paragraphs": paragraphs, "undoTitles": len(titles)}
    finally:
        doc.setModified(False)
        doc.close(True)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=60) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"paragraph_select: FAIL: {err}")
    print("paragraph_select: PASS")
