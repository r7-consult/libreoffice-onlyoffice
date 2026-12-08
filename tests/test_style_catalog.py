"""Prove a plugin's ApiStyle (named paragraph/character catalogue) reaches Writer as real UNO
style objects, formats them through GetTextPr/GetParaPr, bases one on another, and reverts with one
Undo."""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "style-catalog"
SEED = "First"
MARKER = "PASSED"
STYLE = "CV Heading"
RUN_STYLE = "CV Run"


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        body.setString(SEED)
        paragraph = body.createEnumeration().nextElement()
        undo = doc.getUndoManager()
        undo.clear()

        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if body.getString() == SEED + MARKER and undo.isUndoPossible():
                break
            time.sleep(0.25)
        assert body.getString() == SEED + MARKER, "Fixture readback did not append PASSED"

        # The styles are the document's own UNO styles, not shim state.
        families = doc.getStyleFamilies()
        paragraph_styles = families.getByName("ParagraphStyles")
        character_styles = families.getByName("CharacterStyles")
        assert paragraph_styles.hasByName(STYLE), f"{STYLE} not in ParagraphStyles"
        assert paragraph_styles.hasByName("Heading 1"), "Heading 1 missing"
        assert character_styles.hasByName(RUN_STYLE), f"{RUN_STYLE} not in CharacterStyles"
        assert not paragraph_styles.hasByName(RUN_STYLE), "a run style must not land in ParagraphStyles"

        style = paragraph_styles.getByName(STYLE)
        # Real UNO formatting, both families, read from the style object itself.
        assert style.getPropertyValue("CharWeight") == 150.0, (
            f"CharWeight={style.getPropertyValue('CharWeight')!r}, expected bold 150"
        )
        assert style.getPropertyValue("CharHeight") == 20.0, "CharHeight mismatch"
        assert style.getPropertyValue("CharColor") == 0x0A141E, (
            f"CharColor={style.getPropertyValue('CharColor'):#x}, expected 0x0a141e"
        )
        assert style.getPropertyValue("ParaAdjust") == 3, "ParaAdjust not centered (CENTER=3)"
        assert style.getPropertyValue("ParaKeepTogether") is True, "ParaKeepTogether not set"
        # SetBasedOn resolved to the real XStyle parent.
        assert style.getParentStyle() == "Heading 1", (
            f"ParentStyle={style.getParentStyle()!r}, expected Heading 1"
        )

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
        undo.undo()
        assert body.getString() == SEED, "Undo did not remove the marker"
        # Undo removes the created styles (they were created inside the same command context).
        families = doc.getStyleFamilies()
        assert not families.getByName("ParagraphStyles").hasByName(STYLE), "Undo left the paragraph style"
        assert not families.getByName("CharacterStyles").hasByName(RUN_STYLE), "Undo left the run style"
        assert not undo.isUndoPossible(), "Undo left an extra action"
        return {
            "body": SEED + MARKER,
            "style": STYLE,
            "CharWeight": 150.0,
            "CharHeight": 20.0,
            "CharColor": "#0A141E",
            "ParaAdjust": 3,
            "ParaKeepTogether": True,
            "basedOn": "Heading 1",
            "runStyle": RUN_STYLE,
            "undoTitles": len(titles),
            "restored": True,
        }
    finally:
        doc.setModified(False)
        doc.close(True)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=90) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"style_catalog: FAIL: {err}")
    print("style_catalog: PASS")
