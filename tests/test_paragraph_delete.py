"""Prove ApiParagraph.Delete() removes the paragraph and its mark, as one Undo action.

`ApiParagraph.prototype.Delete` (upstream word/apiBuilder.js:11397) removes the current paragraph from
its parent content (`Remove_FromContent(posInParent, 1, true)`) and returns false when the paragraph has
no parent (`posInParent === -1`). The new native `writer.deleteParagraph(index)` maps this onto
`XText::removeTextContent(paragraphRange)`. Measured on 25.8.7.3: that deletes the paragraph TEXT and its
paragraph MARK, so ALPHA/BRAVO/CHARLIE -> ALPHA/CHARLIE (body "ALPHA\nCHARLIE"), records exactly ONE Undo
action ("Delete Paragraphs"), and one Undo restores the paragraph in place. Deleting the only paragraph
is a silent no-op, so the op returns false there.

Hooks-off build: the fixture asserts every read in-command (seed paragraphs, the shrinking list after each
delete, the re-resolved second index, and the refused only-paragraph delete) and throws on any mismatch,
then appends the marker "PASSED" to the surviving paragraph as the single observable edit. This gate proves
through UNO:
  1. the surviving paragraph carries the marker            -> every in-command assertion passed;
  2. exactly one Undo action                               -> the deletes joined the one CommandEngine
     context (measured: the raw op alone records "Delete Paragraphs", but inside the command its
     removeTextContent joins the caller's context, whose title is "Plugin command #N"; a second action
     would mean a stray context was opened);
  3. one Undo restores the deleted paragraphs in place     -> the mark really went with the paragraph.

All three deletes plus the marker run in the one command the fixture issues, so the whole sequence is one
Undo action that restores ALPHA/BRAVO/CHARLIE. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "paragraph-delete"
SEED_TEXT = ("ALPHA", "BRAVO", "CHARLIE")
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


def _paragraph_texts(doc):
    return [p.getString() for p in _body_paragraphs(doc)]


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        # `setString("A\nB")` inserts LINE breaks, not paragraph breaks. Build three real paragraphs
        # with insertControlCharacter(PARAGRAPH_BREAK).
        text_cursor = body.createTextCursor()
        body.insertString(text_cursor, SEED_TEXT[0], False)
        for text in SEED_TEXT[1:]:
            body.insertControlCharacter(text_cursor, PARAGRAPH_BREAK, False)
            body.insertString(text_cursor, text, False)
        paragraphs = _body_paragraphs(doc)
        if len(paragraphs) != 3:
            raise RuntimeError(f"seed produced {len(paragraphs)} paragraphs, expected 3")
        seeded = _paragraph_texts(doc)
        undo = doc.getUndoManager()
        undo.clear()

        controller = doc.getCurrentController()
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
            if body.getString() == SEED_TEXT[0] + MARKER and undo.isUndoPossible():
                break
            time.sleep(0.25)

        after_delete = _paragraph_texts(doc)
        body_after = body.getString()
        titles = undo.getAllUndoActionTitles()
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]

        # 1. In-command assertions passed: only ALPHA survives, and the marker landed on it.
        assert after_delete == [SEED_TEXT[0] + MARKER], \
            f"live paragraphs after delete = {after_delete!r}, expected ['ALPHAPASSED']"
        assert body_after == SEED_TEXT[0] + MARKER, f"body = {body_after!r}"
        # 2. Exactly one Undo action: the deletes joined the command's own context (measured: the raw op
        #    alone records "Delete Paragraphs"; inside the command it joins that context, titled
        #    "Plugin command #N"). A second action would mean a stray Undo context was opened.
        assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), \
            f"Undo title {titles[0]!r} is not the host command context"
        # 3. One Undo restores the deleted paragraphs (and drops the appended marker with them).
        undo.undo()
        restored = _paragraph_texts(doc)
        assert restored == list(SEED_TEXT), \
            f"one Undo restored {restored!r}, expected {list(SEED_TEXT)!r}"
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": seeded,
            "afterDelete": after_delete,
            "body": body_after,
            "undoTitles": titles,
            "restored": restored,
        }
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
        sys.exit(f"paragraph_delete: FAIL: {err}")
    print("paragraph_delete: PASS")
