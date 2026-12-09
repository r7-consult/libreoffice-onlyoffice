"""Prove ApiDocument.Push(detached paragraph) appends one formatted body paragraph, as one Undo action.

`ApiDocumentContent.prototype.Push` (upstream word/apiBuilder.js:6773) appends a detached paragraph to
the document body and answers true; a paragraph already used in the document answers false
(`IsUseInDocument`). This host maps it onto `writer.appendParagraph(segments, paraProps)`: the C++
side inserts one PARAGRAPH_BREAK at the body's own end, re-resolves the new last paragraph, applies
the six MLR-42 paragraph properties while it is still empty, then inserts the runs (text pass, then
per-run character properties). Measured on 25.8.7.3: a paragraph break at `body.getEnd()` appends one
paragraph after any trailing table, and the whole command is ONE Undo action titled
`Plugin command #N`; one Undo restores the seed.

Hooks-off build: the fixture asserts every read in-command (seed, the pushed paragraph list, the
carried paragraph properties, the repeat-Push false, the empty push, and the five refusals) and
throws on any mismatch. It then appends "PASSED" to the pushed paragraph as the single observable
edit. This gate proves through UNO:
  1. the pushed paragraph carries the marker          -> every in-command assertion passed;
  2. the bold/plain split of the pushed runs          -> run character properties survived the append;
  3. ParaAdjust/ParaBottomMargin on the new paragraph -> detached ParaPr was carried across the Push;
  4. exactly one Undo action                          -> the append joined the command's context;
  5. one Undo restores the seed paragraphs            -> the paragraph mark and text were one edit.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "paragraph-push"
SEED_TEXT = "ALPHA"
BOLD = "BRAVO"
PLAIN = "CHARLIE"
MARKER = "PASSED"
BOLD_WEIGHT = 150.0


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


def _portions(paragraph):
    """Every portion of one paragraph as (text, CharWeight)."""
    out = []
    enum = paragraph.createEnumeration()
    while enum.hasMoreElements():
        portion = enum.nextElement()
        try:
            weight = float(portion.getPropertyValue("CharWeight"))
        except Exception:  # noqa: BLE001 - non-text portion
            continue
        out.append((portion.getString(), weight))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        # One real paragraph "ALPHA" (setString("A\nB") would insert LINE breaks, not paragraph
        # breaks). Push appends at the body end, so the seed caret position does not matter.
        text_cursor = body.createTextCursor()
        body.insertString(text_cursor, SEED_TEXT, False)
        paragraphs = _body_paragraphs(doc)
        if len(paragraphs) != 1:
            raise RuntimeError(f"seed produced {len(paragraphs)} paragraphs, expected 1")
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

        # The fixture pushes BRAVO+CHARLIE (with formatting), an empty paragraph, then appends
        # PASSED to the pushed one: ALPHA / BRAVOCHARLIEPASSED / "".
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            texts = _paragraph_texts(doc)
            if texts == [SEED_TEXT, BOLD + PLAIN + MARKER, ""] and undo.isUndoPossible():
                break
            time.sleep(0.25)

        after_push = _paragraph_texts(doc)
        titles = undo.getAllUndoActionTitles()
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]

        # 1. In-command assertions passed: the pushed paragraph exists with the marker, and the
        #    empty push appended one more (empty) paragraph.
        assert after_push == [SEED_TEXT, BOLD + PLAIN + MARKER, ""], \
            f"live paragraphs after push = {after_push!r}"

        # 2. Run character properties survived the append: BRAVO is bold (>= 150), CHARLIE (merged
        #    with the plain PASSED marker) is not.
        pushed = _body_paragraphs(doc)[1]
        split = _portions(pushed)
        bold = [(text, weight) for text, weight in split if BOLD in text]
        plain = [(text, weight) for text, weight in split if text.startswith(PLAIN)]
        assert len(bold) == 1, f"pushed portions = {split!r}, expected one BRAVO portion"
        assert bold[0][0] == BOLD, f"BRAVO portion = {bold[0]!r}"
        assert bold[0][1] >= BOLD_WEIGHT, f"BRAVO CharWeight {bold[0][1]} < {BOLD_WEIGHT} (bold lost)"
        assert len(plain) == 1, f"pushed portions = {split!r}, expected one CHARLIE portion"
        assert plain[0][0] == PLAIN + MARKER, f"CHARLIE portion = {plain[0]!r}"
        assert plain[0][1] < BOLD_WEIGHT, f"CHARLIE CharWeight {plain[0][1]} >= {BOLD_WEIGHT}"

        # 3. The detached paragraph properties were carried into the new Writer paragraph.
        adjustment = int(pushed.getPropertyValue("ParaAdjust"))
        bottom_margin = int(pushed.getPropertyValue("ParaBottomMargin"))
        assert adjustment == 3, f"ParaAdjust = {adjustment}, expected 3 (center)"
        assert bottom_margin == 423, f"ParaBottomMargin = {bottom_margin}, expected 423 (240 twips)"

        # 4. Exactly one Undo action: the append joined the command's own context (measured title
        #    `Plugin command #N`). A second action would mean a stray Undo context was opened.
        assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), \
            f"Undo title {titles[0]!r} is not the host command context"

        # 5. One Undo removes the pushed paragraphs and the marker with them.
        undo.undo()
        restored = _paragraph_texts(doc)
        assert restored == [SEED_TEXT], f"one Undo restored {restored!r}, expected ['{SEED_TEXT}']"
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": seeded,
            "afterPush": after_push,
            "pushedPortions": split,
            "paraAdjust": adjustment,
            "paraBottomMargin": bottom_margin,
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
        sys.exit(f"paragraph_push: FAIL: {err}")
    print("paragraph_push: PASS")
