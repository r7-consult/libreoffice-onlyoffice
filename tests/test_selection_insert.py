"""Gate: multi-segment InsertContent over a live Writer selection replaces it in order.

Regression for defect A (measured on 25.8.7.3): insertString(..., replace=false) does NOT delete a
non-collapsed cursor selection, and the reused cursor's anchor moves after each insert. The selected
text therefore interleaved between segments ("ALAA\\tBBCCPH\\nA" instead of "ALAA\\tBB\\nCCA") and
per-run formatting landed on the wrong characters.

The gate selects [2,4) = "PH" in ALPHA, sends a paragraph made of a bold "AA" run, a tab, a plain
"BB" run, a soft line break and "CC" through InsertContent, then asserts through UNO: the exact text
order, the bold run's properties, that the following run stays plain, one Plugin command Undo, and
one Undo restoring the seed. An API reply is never accepted as proof.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "selection-insert"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
SELECT_LEFT = 2  # "PH" in ALPHA
SELECT_RIGHT = 4
EXPECTED = "ALAA\tBB\nCCA"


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


def _portions(paragraph):
    """(text, CharWeight) for every text portion in one paragraph."""
    out = []
    enum = paragraph.createEnumeration()
    while enum.hasMoreElements():
        portion = enum.nextElement()
        try:
            out.append((portion.getString(), float(portion.getPropertyValue("CharWeight"))))
        except Exception:  # noqa: BLE001 - non-text portion
            continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        assert [p.getString() for p in _paras(doc)] == [ALPHA, BRAVO], "seed paragraphs"
        controller = doc.getCurrentController()
        selection = doc.getText().createTextCursor()
        selection.gotoStart(False)
        selection.goRight(SELECT_LEFT, False)
        selection.goRight(SELECT_RIGHT - SELECT_LEFT, True)
        assert selection.getString() == "PH", f"selection is {selection.getString()!r}, expected 'PH'"
        assert controller.select(selection), "Writer did not accept the live selection"
        undo = doc.getUndoManager()
        undo.clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        import time
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            texts = [p.getString() for p in _paras(doc)]
            if len(texts) == 2 and texts[0] == EXPECTED:
                break
            time.sleep(0.25)

        live = _paras(doc)
        texts = [p.getString() for p in live]
        assert len(live) == 2, f"InsertContent must not add or drop paragraphs; got {texts!r}"
        assert texts[0] == EXPECTED, (
            f"caret paragraph is {texts[0]!r}, expected {EXPECTED!r}; "
            "selected text interleaved between segments means the live selection was not replaced")
        assert texts[1] == BRAVO, f"BRAVO changed: {texts[1]!r}"

        portions = _portions(live[0])
        bold = [weight for text, weight in portions if "AA" in text]
        plain = [weight for text, weight in portions if "BB" in text or "CC" in text]
        assert bold, f"bold run 'AA' not found in portions {portions!r}"
        assert all(weight >= 150.0 for weight in bold), f"AA is not bold: {portions!r}"
        assert plain, f"plain runs not found in portions {portions!r}"
        assert all(weight < 150.0 for weight in plain), f"BB/CC inherited bold: {portions!r}"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"
        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [ALPHA, BRAVO], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        return {
            "seed": [ALPHA, BRAVO],
            "selection": "PH",
            "after": texts,
            "portions": portions,
            "undoTitles": titles,
            "restored": restored,
        }
    finally:
        _close(doc)


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        result = _writer_pass(office)
    print(json.dumps({"writer": result}, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"selection_insert: FAIL: {err}")
    print("selection_insert: PASS")
