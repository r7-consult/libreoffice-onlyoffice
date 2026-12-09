"""Gate: executeMethod("GetCurrentWord") reads the caret word and ReplaceCurrentWord rewrites it (MLR-57).

Upstream Word-based plugins (context_menu_example, example_search_replace) call GetCurrentWord to read
the word at the caret and ReplaceCurrentWord(text) to replace exactly that word. The host implemented both
in `src/document_bridge.cxx` (caret-anchored `XWordCursor`), but until now only a log-only `probe-real`
fixture exercised them: `tests/test_stage12.py` pins the *denied* replies, not a document effect.

The fixture upper-cases whatever GetCurrentWord returns and writes it back with ReplaceCurrentWord. The
Python gate then reads the Writer body through UNO, so a wrong read (empty word, or the whole line) or a
wrong replaced span changes the text and fails. This is a document-effect gate, not an API reply check.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "word-ops"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
# "alpha beta" with the caret inside "beta": upper-casing the caret word must give "alpha BETA" only.
LINE = "alpha beta"
EXPECTED = "alpha BETA"
ALPHA = "ALPHA"
BRAVO = "BRAVO"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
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
    text.insertString(cursor, LINE, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, ALPHA, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, BRAVO, False)


def _caret_inside_beta(doc):
    """Collapse the view cursor inside ``beta`` so GetCurrentWord's word navigation is unambiguous."""
    controller = doc.getCurrentController()
    body = doc.getText().createTextCursor()
    body.gotoStart(False)
    body.goRight(len("alpha be"), False)  # collapsed caret between "be" and "ta"
    assert controller.select(body), "Writer did not accept the caret"


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        assert [p.getString() for p in _paras(doc)] == [LINE, ALPHA, BRAVO], "seed paragraphs"
        _caret_inside_beta(doc)
        undo = doc.getUndoManager()
        undo.clear()
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        import time
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "method|error" in line]
            assert not errors, f"Plugin method failed: {errors!r}"
            texts = [p.getString() for p in _paras(doc)]
            if len(texts) == 3 and texts[0] == EXPECTED and texts[1] == ALPHA and texts[2] == BRAVO:
                break
            time.sleep(0.25)
        else:
            texts = [p.getString() for p in _paras(doc)]
            raise AssertionError(f"ReplaceCurrentWord did not rewrite exactly the caret word: {texts!r}")
        assert texts[0] == EXPECTED, f"caret paragraph is {texts[0]!r}, expected {EXPECTED!r}"
        assert texts[1:] == [ALPHA, BRAVO], f"neighbouring paragraphs changed: {texts!r}"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [LINE, ALPHA, BRAVO], f"one Undo restored {restored!r}"
        errors = [line for line in harness.read_log_lines()[mark:] if "method|error" in line]
        assert not errors, f"Unexpected method error: {errors!r}"
        return {"seed": [LINE, ALPHA, BRAVO], "after": texts, "undoTitles": titles,
                "restored": restored}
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
        sys.exit(f"word_ops: FAIL: {err}")
    print("word_ops: PASS")
