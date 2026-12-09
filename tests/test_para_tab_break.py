"""Prove ApiParagraph.AddTabStop/AddLineBreak and ApiRun.AddTabStop insert a real tab and soft line break
into Writer, with a single Undo.

Upstream ONLYOFFICE appends a control run and returns an ApiRun (word/apiBuilder.js:11512-11518,
:11187-11193; ApiRun.AddTabStop :13701). This host inserts the control character through the same
segment model as text (extended insertSegmentsAt in src/api_bridge.cxx): a segment {tab:true} inserts a
literal TAB, {lineBreak:true} inserts ControlCharacter::LINE_BREAK (a soft break, NOT a new paragraph).
Both are real text positions of length 1. The paragraph methods return `this`; the run methods append one
trailing control character after the run's text. Rule MLR-53.

Hooks-off build: the fixture asserts every read in-command and throws on any mismatch. It then appends
"PASSED" to BRAVO as the single observable edit. This gate proves through UNO that the pushed paragraph's
string carries a real TAB and a real "\n" soft break, that ALPHA is untouched, and that one Undo restores
the seed text. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "para-tab-break"
MARKER = "PASSED"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
# Measured representation of the pushed paragraph. A tab is a literal "\t" (code point 9); a soft line
# break is ControlCharacter::LINE_BREAK which getString() reports as "\n" (code point 10). This gate
# asserts the ACTUAL string UNO returns, not an assumed one.
PUSHED = "entry1\t\ntail"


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
        pushed = after[2]
        assert "\t" in pushed, f"pushed paragraph has no real TAB: {pushed!r}"
        assert "\n" in pushed, f"pushed paragraph has no soft line break: {pushed!r}"
        assert pushed.count("\n") == 1, f"expected one soft break, got {pushed.count(chr(10))}: {pushed!r}"
        code_points = [ord(c) for c in pushed]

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
            "pushedCodePoints": code_points,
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
        sys.exit(f"para_tab_break: FAIL: {err}")
    print("para_tab_break: PASS")
