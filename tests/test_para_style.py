"""Prove ApiParagraph.SetStyle(style) applies a paragraph style to a live Writer paragraph and that a
detached paragraph's style survives ApiDocument.Push, with a single Undo.

Upstream ONLYOFFICE defines the paragraph-style base method on ApiParaPr (word/apiBuilder.js:18360-18400)
and inherits it as ApiParagraph.SetStyle; cvbuilder calls it on detached paragraphs
(`oParagraph.SetStyle(oHeading1Style)`) before Push. This host maps a live call onto
`writer.setParaProps` writing Writer's `ParaStyleName` (an existing XPropertySet property, value
OUString; the empty string is "Default Paragraph Style") and a detached call onto the same `paraProps`
bag carried by `writer.appendParagraph` (applied while the paragraph is still empty, so per-run
formatting still wins for per-run keys). No new native op; every write joins the command's one
`Plugin command #N` Undo. Rule MLR-52.

Hooks-off build: the fixture asserts every read in-command and throws on any mismatch. It then appends
"PASSED" to BRAVO as the single observable edit. This gate proves through UNO that ALPHA carries the
applied style, that both pushed paragraphs carry their styles, and that one Undo restores the seed
text and clears both ParaStyleName values back to "Default Paragraph Style". An API reply is never
accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "para-style"
MARKER = "PASSED"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
STYLED = "STYLED"
VIA_PR = "VIA_PR"
CUSTOM_STYLE = "Slice 39 Style"
LIVE_STYLE = "Heading 1"
# Measured on 25.8.7.3: a fresh Writer paragraph's ParaStyleName is the UNO name "Standard"
# (the ODF/UI name is "Default Paragraph Style"); the ADR records the ACTUAL observed value.
DEFAULT_STYLE = "Standard"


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


def _styles(doc):
    return [p.getPropertyValue("ParaStyleName") for p in _paras(doc)]


def _seed(doc):
    """ALPHA / BRAVO, both default-styled."""
    text = doc.getText()
    cursor = text.createTextCursor()
    text.insertString(cursor, ALPHA, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, BRAVO, False)


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        paras = _paras(doc)
        assert len(paras) == 2, f"seed produced {len(paras)} paragraphs, expected 2"
        assert [p.getString() for p in paras] == [ALPHA, BRAVO], \
            f"seed text = {[p.getString() for p in paras]!r}"
        baseline = _styles(doc)
        assert baseline == [DEFAULT_STYLE, DEFAULT_STYLE], \
            f"seed ParaStyleName baseline = {baseline!r}, expected {DEFAULT_STYLE!r} for both"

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
            if body == [ALPHA, BRAVO + MARKER, STYLED, VIA_PR] and undo.isUndoPossible():
                break
            time.sleep(0.25)

        after = [p.getString() for p in _paras(doc)]
        assert after == [ALPHA, BRAVO + MARKER, STYLED, VIA_PR], \
            f"live paragraphs after style = {after!r}"
        styles_after = _styles(doc)
        assert styles_after[0] == LIVE_STYLE, \
            f"ALPHA ParaStyleName = {styles_after[0]!r}, expected {LIVE_STYLE!r}"
        assert styles_after[1] == DEFAULT_STYLE, \
            f"BRAVO ParaStyleName = {styles_after[1]!r}, must stay {DEFAULT_STYLE!r}"
        assert styles_after[2] == CUSTOM_STYLE, \
            f"pushed STYLED ParaStyleName = {styles_after[2]!r}, expected {CUSTOM_STYLE!r} (detached SetStyle lost)"
        assert styles_after[3] == CUSTOM_STYLE, \
            f"pushed VIA_PR ParaStyleName = {styles_after[3]!r}, expected {CUSTOM_STYLE!r} (ApiParaPr.SetStyle lost)"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"

        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [ALPHA, BRAVO], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        restored_styles = _styles(doc)
        assert restored_styles == [DEFAULT_STYLE, DEFAULT_STYLE], \
            f"one Undo must clear both ParaStyleName values back to {DEFAULT_STYLE!r}, got {restored_styles!r}"
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": [ALPHA, BRAVO],
            "baselineStyles": baseline,
            "after": after,
            "stylesAfter": styles_after,
            "undoTitles": titles,
            "restored": restored,
            "restoredStyles": restored_styles,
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
        sys.exit(f"para_style: FAIL: {err}")
    print("para_style: PASS")
