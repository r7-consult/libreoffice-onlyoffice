"""UNO gate for ApiTextPr character properties (slice 34)."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "text-pr-extra"
MARKER = "PASSED"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:
            pass


def _paras(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:
            continue
    return out


def _portions(doc):
    out = []
    for p in _paras(doc):
        enum = p.createEnumeration()
        while enum.hasMoreElements():
            portion = enum.nextElement()
            try:
                out.append((portion.getString(), {
                    "CharStrikeout": int(portion.getPropertyValue("CharStrikeout")),
                    "CharCaseMap": int(portion.getPropertyValue("CharCaseMap")),
                    "CharKerning": int(portion.getPropertyValue("CharKerning")),
                    "CharWeight": float(portion.getPropertyValue("CharWeight")),
                }))
            except Exception:
                continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        cursor = text.createTextCursor()
        text.insertString(cursor, "ALPHA", False)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        text.insertString(cursor, "BRAVO", False)
        paras = _paras(doc)
        assert len(paras) == 2, f"seed produced {len(paras)} paragraphs, expected 2"
        select = text.createTextCursor()
        select.gotoEnd(False)
        select.goLeft(len("BRAVO"), True)
        controller = doc.getCurrentController()
        if not controller.select(select):
            raise RuntimeError("Writer did not select BRAVO")
        undo = doc.getUndoManager()
        undo.clear()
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
            if body == ["ALPHA", "BRAVO" + MARKER] and undo.isUndoPossible():
                break
            time.sleep(0.25)

        after = [p.getString() for p in _paras(doc)]
        assert after == ["ALPHA", "BRAVO" + MARKER], f"live paragraphs after format = {after!r}"
        portions = _portions(doc)
        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"

        bravo = [p for p in portions if p[0].startswith("BRAVO")]
        assert len(bravo) == 1, f"BRAVO portion = {portions!r}"
        assert bravo[0][1]["CharStrikeout"] in (1, 2), f"BRAVO CharStrikeout = {bravo[0][1]!r}"
        # Caps + smallCaps both set CharCaseMap; the last applied wins. Record the observed value.
        assert bravo[0][1]["CharCaseMap"] in (1, 4), f"BRAVO CharCaseMap = {bravo[0][1]!r}"
        assert bravo[0][1]["CharKerning"] == 423, f"BRAVO CharKerning = {bravo[0][1]!r}"

        alpha = [p for p in portions if p[0] == "ALPHA"]
        assert len(alpha) == 1, f"ALPHA portion = {portions!r}"
        assert alpha[0][1]["CharStrikeout"] == 0, f"ALPHA CharStrikeout = {alpha[0][1]!r}"
        assert alpha[0][1]["CharCaseMap"] == 0, f"ALPHA CharCaseMap = {alpha[0][1]!r}"
        assert alpha[0][1]["CharKerning"] == 0, f"ALPHA CharKerning = {alpha[0][1]!r}"

        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        # The seed paragraphs are created OUTSIDE any command, so one Undo removes only the
        # command's edits: the appended marker and the applied character properties, both of which
        # joined this command's single Undo context.
        assert restored == ["ALPHA", "BRAVO"], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        restored_portions = _portions(doc)
        bravo_restored = [p for p in restored_portions if p[0] == "BRAVO"]
        assert len(bravo_restored) == 1, f"restored BRAVO portion = {restored_portions!r}"
        assert bravo_restored[0][1]["CharStrikeout"] == 0, f"restored BRAVO CharStrikeout = {bravo_restored[0][1]!r}"
        assert bravo_restored[0][1]["CharCaseMap"] == 0, f"restored BRAVO CharCaseMap = {bravo_restored[0][1]!r}"
        assert bravo_restored[0][1]["CharKerning"] == 0, f"restored BRAVO CharKerning = {bravo_restored[0][1]!r}"
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": ["ALPHA", "BRAVO"],
            "after": after,
            "portions": portions,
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
        sys.exit(f"text_pr_extra: FAIL: {err}")
    print("text_pr_extra: PASS")
