"""Prove ApiParagraph.SetTabs / ApiParaPr.SetTabs write REAL Writer paragraph tab stops, with one Undo.

Upstream ONLYOFFICE ApiParaPr.SetTabs(aPos, aVal) (word/apiBuilder.js:19203-19217) returns false unless
both arguments are equal-length arrays, positions are twips, values are "left"|"center"|"right"|"decimal"
(plus num/clear/bar, which this host refuses). This host writes Writer's ParaTabStops
(sequence<com.sun.star.style.TabStop>) through the same applyParagraphProperties owner that writes jc /
spacing / style. MEASURED on 25.8.7.3 and 25.2.3.2: Position is in 1/100 mm (centi-mm), so a twips position
becomes round(twips * 2540/1440) -- 4320 twips -> 7620, 7200 -> 12700 -- and the read side divides back.
Rule MLR-54.

Hooks-off build: the fixture asserts every read in-command and throws on any mismatch. It then appends
"PASSED" to BRAVO as the single observable textual edit. This gate proves through UNO that the pushed
paragraph's ParaTabStops is a 2-element sequence with CENTER/RIGHT alignment at the measured positions, that
its text carries a real TAB and soft break ("\tBibliography\nentry"), that ALPHA is untouched, and that one
Undo restores the seed. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "para-tabs"
MARKER = "PASSED"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
# MEASURED pushed paragraph string: a real TAB (code point 9), the caption, a soft line break
# (ControlCharacter::LINE_BREAK, reported as "\n", code point 10), then the entry text.
PUSHED = "\tBibliography\nentry"
# MEASURED twips->centi-mm conversion for the two stops. Asserted against the ACTUAL read-back below.
STOPS_TWIPS = (4320, 7200)
STOPS_ALIGN = ("CENTER", "RIGHT")
TWIP_TO_CENTIMM = 2540.0 / 1440.0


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


def _seed(doc):
    text = doc.getText()
    cursor = text.createTextCursor()
    text.insertString(cursor, ALPHA, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, BRAVO, False)


def _tab_stops(paragraph):
    """The paragraph's ParaTabStops as [(Position, Alignment-name)], the values UNO actually stored.

    TabAlign is a com.sun.star.style.TabAlign enum, not a number; compare it by its ``value`` name."""
    value = paragraph.getPropertyValue("ParaTabStops")
    out = []
    for stop in value:
        align = getattr(stop.Alignment, "value", str(stop.Alignment))
        out.append((int(stop.Position), align))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        paras = _paras(doc)
        assert len(paras) == 2, f"seed produced {len(paras)} paragraphs, expected 2"
        assert [p.getString() for p in paras] == [ALPHA, BRAVO], \
            f"seed text = {[p.getString() for p in paras]!r}"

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
        assert after == [ALPHA, BRAVO + MARKER, PUSHED], f"live paragraphs after push = {after!r}"
        assert after[0] == ALPHA, f"ALPHA was changed: {after[0]!r}"
        pushed = after[2]
        assert "\t" in pushed, f"pushed paragraph has no real TAB: {pushed!r}"
        assert "\n" in pushed, f"pushed paragraph has no soft line break: {pushed!r}"
        assert pushed.count("\n") == 1, f"expected one soft break, got {pushed.count(chr(10))}: {pushed!r}"

        # The proof of the tab-stop write: the pushed (last) paragraph's ParaTabStops through UNO.
        live = _paras(doc)
        stops = _tab_stops(live[2])
        assert len(stops) == 2, f"ParaTabStops has {len(stops)} stops, expected 2: {stops!r}"
        expected_positions = [round(twips * TWIP_TO_CENTIMM) for twips in STOPS_TWIPS]
        actual_positions = [pos for pos, _ in stops]
        assert actual_positions == expected_positions, (
            f"ParaTabStops Position = {actual_positions}, expected (measured twips->1/100mm) "
            f"{expected_positions}")
        actual_align = [align for _, align in stops]
        assert actual_align == list(STOPS_ALIGN), \
            f"ParaTabStops Alignment = {actual_align}, expected {list(STOPS_ALIGN)}"
        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"

        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [ALPHA, BRAVO], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": [ALPHA, BRAVO],
            "after": after,
            "pushedString": pushed,
            "pushedCodePoints": [ord(c) for c in pushed],
            "tabStops": {"positions": actual_positions, "alignments": actual_align,
                         "expectedPositions": expected_positions,
                         "unit": "1/100 mm (centi-mm); round(twips*2540/1440)"},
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
        sys.exit(f"para_tabs: FAIL: {err}")
    print("para_tabs: PASS")
