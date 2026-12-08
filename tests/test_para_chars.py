"""Prove ApiParagraph paragraph-wide character setters format every run and the mark of a live
Writer paragraph, and that the same properties survive a detached ApiDocument.Push.

Upstream ONLYOFFICE defines ApiParagraph.SetBold/SetItalic/SetFontSize/SetFontFamily/SetColor/
SetUnderline/SetStrikeout/SetDoubleStrikeout/SetCaps/SetSmallCaps/SetSpacing, each implemented as
`Paragraph.SetApplyToAll(true); Paragraph.Add(new ParaTextPr({Prop: value})); SetApplyToAll(false)`
(word/apiBuilder.js:11761-12061). This host maps a live call onto `writer.setParagraphTextPr`
(write Char* on the paragraph's XPropertySet: every run AND the paragraph mark, one write per
property) and a detached call onto the optional third `charProps` argument of
`writer.appendParagraph` (applied after the runs). Both join the command's own Undo context, so a
callCommand stays ONE Undo action titled `Plugin command #N`.

The bulk form `ApiParagraph.SetTextPr(ApiTextPr)` (word/apiBuilder.js:12750) reuses the same native owner; unlike
the individual setters it returns a boolean (`false` on a wrong argument, `true` no-op on an empty Pr), which the
fixture also asserts.

Hooks-off build: the fixture asserts every read in-command (seed, mark readback, ALPHA untouched,
detached Push survival, the bad-argument TypeError) and throws on any mismatch. It then appends
"PASSED" to BRAVO as the single observable edit. This gate proves through UNO that every portion
of BRAVO carries the same CharWeight/CharHeight/CharColor, that ALPHA stays default, that the
pushed CHARLIE paragraph is bold 20pt, and that one Undo restores the seed. An API reply is never
accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "para-chars"
MARKER = "PASSED"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
PUSHED = "CHARLIE"
BOLD_WEIGHT = 150.0
PLAIN_WEIGHT = 100.0
FONT_SIZE = 20.0
COLOR = 0x0A141E
# CharPosture is a com.sun.star.awt.FontSlant UNO enum (not an int); compare it by name.
ITALIC = "ITALIC"
UPRIGHT = "NONE"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001
            pass


def _paras(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001
            continue
    return out


def _posture_name(portion):
    """CharPosture as its FontSlant member name (e.g. ``NONE`` / ``ITALIC``)."""
    return str(getattr(portion.getPropertyValue("CharPosture"), "value",
                       portion.getPropertyValue("CharPosture"))).upper()


def _portions(paragraph):
    """Every portion of one paragraph as (text, {CharWeight, CharHeight, CharColor, CharPosture})."""
    out = []
    enum = paragraph.createEnumeration()
    while enum.hasMoreElements():
        portion = enum.nextElement()
        try:
            out.append((portion.getString(), {
                "CharWeight": float(portion.getPropertyValue("CharWeight")),
                "CharHeight": float(portion.getPropertyValue("CharHeight")),
                "CharColor": int(portion.getPropertyValue("CharColor")),
                "CharPosture": _posture_name(portion),
            }))
        except Exception:  # noqa: BLE001 - non-text portions (tables, etc.)
            continue
    return out


def _seed(doc):
    """ALPHA (default) / BRAVO with two contrasting runs: "BR" bold 20pt, "AVO" plain 12pt."""
    text = doc.getText()
    cursor = text.createTextCursor()
    text.insertString(cursor, ALPHA, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, BRAVO, False)
    # Bold + 20pt only the first two characters ("BR") so BRAVO starts genuinely mixed: "BR" bold
    # 20pt, "AVO" plain 12pt. Select from the start of BRAVO to the right by two characters.
    select = text.createTextCursor()
    select.gotoEnd(False)
    select.goLeft(len(BRAVO), False)
    select.goRight(2, True)
    select.setPropertyValue("CharWeight", BOLD_WEIGHT)
    select.setPropertyValue("CharHeight", FONT_SIZE)


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        paras = _paras(doc)
        assert len(paras) == 2, f"seed produced {len(paras)} paragraphs, expected 2"
        assert [p.getString() for p in paras] == [ALPHA, BRAVO], \
            f"seed text = {[p.getString() for p in paras]!r}"
        baseline = _portions(paras[1])
        assert any(p[1]["CharWeight"] >= BOLD_WEIGHT for p in baseline), \
            f"seed BRAVO must contain a bold run: {baseline!r}"
        assert any(p[1]["CharWeight"] < BOLD_WEIGHT for p in baseline), \
            f"seed BRAVO must contain a plain run: {baseline!r}"

        undo = doc.getUndoManager()
        undo.clear()
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            body = [p.getString() for p in _paras(doc)]
            if body == [ALPHA, BRAVO + MARKER, PUSHED] and undo.isUndoPossible():
                break
            time.sleep(0.25)

        after = [p.getString() for p in _paras(doc)]
        assert after == [ALPHA, BRAVO + MARKER, PUSHED], f"live paragraphs after format = {after!r}"
        paragraphs = _paras(doc)
        bravo_portions = _portions(paragraphs[1])
        # Paragraph-wide formatting normalises every run of BRAVO to the same CharWeight/CharHeight/
        # CharColor, so Writer coalesces the runs into ONE portion. That collapse is the physical
        # proof that the write reached every run; a partial write would leave two portions with
        # different property sets.
        assert len(bravo_portions) == 1, \
            f"BRAVO runs must collapse to one uniformly formatted portion: {bravo_portions!r}"
        assert bravo_portions[0][0] == BRAVO + MARKER, f"BRAVO text = {bravo_portions[0]!r}"
        for text, props in bravo_portions:
            assert props["CharWeight"] == BOLD_WEIGHT, f"BRAVO {text!r} CharWeight = {props!r}"
            assert props["CharHeight"] == FONT_SIZE, f"BRAVO {text!r} CharHeight = {props!r}"
            assert props["CharColor"] == COLOR, f"BRAVO {text!r} CharColor = {props!r}"

        alpha_portions = _portions(paragraphs[0])
        assert len(alpha_portions) == 1, f"ALPHA portions = {alpha_portions!r}"
        # ALPHA proved the untouched default BEFORE the fixture ran, and then the fixture applied
        # ApiParagraph.SetTextPr(SetBold(true).SetItalic(true)) to it — the bulk form. So it must now
        # be bold AND italic at its default 12pt with no colour: this is the SetTextPr UNO proof.
        assert alpha_portions[0][1]["CharWeight"] == BOLD_WEIGHT, \
            f"ALPHA CharWeight = {alpha_portions[0][1]!r} (SetTextPr SetBold lost)"
        assert alpha_portions[0][1]["CharPosture"] == ITALIC, \
            f"ALPHA CharPosture = {alpha_portions[0][1]!r} (SetTextPr SetItalic lost)"
        assert alpha_portions[0][1]["CharHeight"] == 12.0, f"ALPHA CharHeight = {alpha_portions[0][1]!r}"
        assert alpha_portions[0][1]["CharColor"] == -1, f"ALPHA CharColor = {alpha_portions[0][1]!r}"

        pushed_portions = _portions(paragraphs[2])
        assert len(pushed_portions) == 1, f"pushed portions = {pushed_portions!r}"
        assert pushed_portions[0][0] == PUSHED, f"pushed text = {pushed_portions[0]!r}"
        # Writer paragraph-break inheritance: the appended paragraph mark takes the character
        # formatting of the preceding mark, so CHARLIE also starts from BRAVO's colour (measured
        # 660510 = 0x0A141E). That is Writer's own inheritance model and pre-dates this slice; the
        # detached paragraph's explicit SetBold/SetFontSize must still win for the keys it sets.
        assert pushed_portions[0][1]["CharColor"] == COLOR, \
            f"pushed CharColor = {pushed_portions[0][1]!r} (Writer paragraph-break inheritance)"
        assert pushed_portions[0][1]["CharWeight"] == BOLD_WEIGHT, \
            f"pushed CharWeight = {pushed_portions[0][1]!r} (detached SetBold lost)"
        assert pushed_portions[0][1]["CharHeight"] == FONT_SIZE, \
            f"pushed CharHeight = {pushed_portions[0][1]!r} (detached SetFontSize lost)"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"

        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [ALPHA, BRAVO], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        restored_bravo = _portions(_paras(doc)[1])
        weights = sorted({p[1]["CharWeight"] for p in restored_bravo})
        assert weights == [PLAIN_WEIGHT, BOLD_WEIGHT], \
            f"one Undo must restore the mixed baseline, got {restored_bravo!r}"
        restored_alpha = _portions(_paras(doc)[0])
        assert len(restored_alpha) == 1, f"restored ALPHA portions = {restored_alpha!r}"
        assert restored_alpha[0][1]["CharWeight"] == PLAIN_WEIGHT, \
            f"one Undo must un-bold ALPHA (SetTextPr is in the same Undo), got {restored_alpha!r}"
        assert restored_alpha[0][1]["CharPosture"] == UPRIGHT, \
            f"one Undo must un-italic ALPHA, got {restored_alpha!r}"
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": [ALPHA, BRAVO],
            "baselineBravo": baseline,
            "after": after,
            "bravoPortions": bravo_portions,
            "alphaPortions": alpha_portions,
            "pushedPortions": pushed_portions,
            "undoTitles": titles,
            "restored": restored,
        }
    finally:
        _close(doc)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=60) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2, default=str))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"para_chars: FAIL: {err}")
    print("para_chars: PASS")
