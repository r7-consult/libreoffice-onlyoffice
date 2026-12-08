"""Prove a plugin's indexed paragraph formatting, readback and single Undo in Writer."""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paragraph-props"
SEED = "First"
MARKER = "PASSED"
# Writer exposes ParaAdjust as a short with these UNO ParagraphAdjust values.
LEFT, CENTER = 0, 3


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        body.setString(SEED)
        paragraph = body.createEnumeration().nextElement()
        paragraph.setPropertyValue("ParaAdjust", LEFT)
        paragraph.setPropertyValue("ParaBottomMargin", 0)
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

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if body.getString() == SEED + MARKER and undo.isUndoPossible():
                break
            time.sleep(0.25)
        assert body.getString() == SEED + MARKER, "Fixture readback did not append PASSED"

        adjustment = paragraph.getPropertyValue("ParaAdjust")
        margin = paragraph.getPropertyValue("ParaBottomMargin")
        titles = undo.getAllUndoActionTitles()
        assert adjustment == CENTER, f"ParaAdjust={adjustment!r}, expected CENTER ({CENTER})"
        assert margin == round(240 * 2540 / 1440), f"ParaBottomMargin={margin!r}"
        assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
        undo.undo()
        assert body.getString() == SEED, "Undo did not remove the marker"
        assert paragraph.getPropertyValue("ParaAdjust") == LEFT, "Undo did not restore alignment"
        assert paragraph.getPropertyValue("ParaBottomMargin") == 0, "Undo did not restore spacing"
        assert not undo.isUndoPossible(), "Undo left an extra action"
        return {"body": SEED + MARKER, "ParaAdjust": "CENTER",
                "ParaBottomMargin": margin, "undoTitles": len(titles), "restored": True}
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
        sys.exit(f"paragraph_props: FAIL: {err}")
    print("paragraph_props: PASS")
