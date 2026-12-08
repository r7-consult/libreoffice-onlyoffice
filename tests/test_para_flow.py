"""Prove a plugin's paragraph-flow properties (spacing line / keep next / keep lines / outline level)
reach Writer as real UNO values, read back through the shim, and revert with one Undo."""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "para-flow"
SEED = "First"
MARKER = "PASSED"
# ONLYOFFICE 360 twips exact -> Writer ParaLineSpacing Height in 1/100 mm.
EXACT_TWIPS = 360
EXACT_HUNDREDTH_MM = round(EXACT_TWIPS * 2540 / 1440)  # 635
OUTLINE = 2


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

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if body.getString() == SEED + MARKER and undo.isUndoPossible():
                break
            time.sleep(0.25)
        assert body.getString() == SEED + MARKER, "Fixture readback did not append PASSED"

        spacing = paragraph.getPropertyValue("ParaLineSpacing")
        assert spacing.Mode == 3, f"ParaLineSpacing.Mode={spacing.Mode!r}, expected FIX (3)"
        assert spacing.Height == EXACT_HUNDREDTH_MM, (
            f"ParaLineSpacing.Height={spacing.Height!r}, expected {EXACT_HUNDREDTH_MM}"
        )
        assert paragraph.getPropertyValue("ParaKeepTogether") is True, "ParaKeepTogether not set"
        # KeepLines is ParaSplit INVERTED.
        assert paragraph.getPropertyValue("ParaSplit") is False, "ParaSplit not cleared by SetKeepLines"
        assert paragraph.getPropertyValue("OutlineLevel") == OUTLINE, "OutlineLevel mismatch"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
        undo.undo()
        assert body.getString() == SEED, "Undo did not remove the marker"
        restored = paragraph.getPropertyValue("ParaLineSpacing")
        assert restored.Mode == 0 and restored.Height == 100, f"Undo did not restore spacing: {restored.Mode},{restored.Height}"
        assert paragraph.getPropertyValue("ParaKeepTogether") is False, "Undo did not restore KeepNext"
        assert paragraph.getPropertyValue("ParaSplit") is True, "Undo did not restore ParaSplit"
        assert paragraph.getPropertyValue("OutlineLevel") == 0, "Undo did not restore OutlineLevel"
        assert not undo.isUndoPossible(), "Undo left an extra action"
        return {
            "body": SEED + MARKER,
            "ParaLineSpacing": [spacing.Mode, spacing.Height],
            "ParaKeepTogether": True,
            "ParaSplit": False,
            "OutlineLevel": OUTLINE,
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
        with harness.checked_office(timeout=60) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"para_flow: FAIL: {err}")
    print("para_flow: PASS")
