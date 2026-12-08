"""Exercise the synthetic Serbian-converter Writer fixture with real selections and Undo.

The fixture follows the pinned plugin's GetSelectedText -> ReplaceTextSmart sequence.
Its uppercase conversion makes the edits and the scalar-length change in "aßc" observable.
Read paragraph text and every character weight from Writer at each history step.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "serbian-writer-para"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
LENGTH_REFUSAL = "ReplaceTextSmart cannot map length-changing text across formatting runs"
FIELD_REFUSAL = "ReplaceTextSmart needs plain text; selection contains TextField"
PLAIN, BOLD = 100.0, 150.0

# Seed: paragraph 0 has a soft line break; paragraph 1 is a second paragraph.
P0_LINE0 = "Danas je lep"
P0_LINE1 = "dan"
P1 = "Zena i muskarac"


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


def _open_deck_and_wait(office, frame, refusal=None):
    mark = harness.log_mark()
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
    assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

    # Only the ReplaceTextSmart callback closes the fixture. Document checks can now run
    # after method completion, including the refusal case where the text never changes.
    closed = harness.wait_for_new_log(mark, lambda line: f"|protocol|close|{PLUGIN}|" in line)
    assert closed, f"ReplaceTextSmart callback did not close the fixture: {harness.read_log_lines()[mark:][-8:]!r}"
    errors = [line for line in harness.read_log_lines()[mark:] if "|protocol|method-error|" in line]
    if refusal:
        assert len(errors) == 1 and f"|method-error|ReplaceTextSmart|{refusal}" in errors[0], errors
    else:
        assert not errors, f"Unexpected method error: {errors!r}"
    # Writer restores the last active deck on the next new document. Keep fixture init
    # under the gate's control until that document has its seed and selection.
    harness.show_sidebar_deck(office, frame, "PropertyDeck")


def _seed(doc):
    text = doc.getText()
    text.setString(P0_LINE0)
    # soft line break inside paragraph 0, then "dan"
    cursor = text.createTextCursorByRange(text.getEnd())
    text.insertControlCharacter(cursor, 1, False)  # ControlCharacter.LINE_BREAK == 1 (soft break)
    text.insertString(cursor, P0_LINE1, False)
    # paragraph break, then paragraph 1
    text.insertControlCharacter(cursor, 0, False)  # ControlCharacter.PARAGRAPH_BREAK == 0
    text.insertString(cursor, P1, False)


def _select_all(doc, controller):
    cursor = doc.getText().createTextCursor()
    cursor.gotoStart(False)
    cursor.gotoEnd(True)
    if not controller.select(cursor):
        raise RuntimeError("Writer did not select the document text")


def _range(paragraph, offset, length):
    cursor = paragraph.getText().createTextCursorByRange(paragraph.getStart())
    if offset:
        assert cursor.goRight(offset, False), f"Could not reach scalar offset {offset}"
    assert cursor.goRight(length, True), f"Could not select {length} scalars at {offset}"
    return cursor


def _char_weight(paragraph, offset):
    return _range(paragraph, offset, 1).getPropertyValue("CharWeight")


def _assert_state(stage, doc, texts, weights, colors=None):
    paragraphs = _paras(doc)
    actual_texts = [p.getString() for p in paragraphs]
    assert actual_texts == texts, f"{stage}: paragraphs {actual_texts!r}, expected {texts!r}"
    for i, (p, value) in enumerate(zip(paragraphs, texts)):
        actual = [_char_weight(p, j) for j in range(len(value))]
        assert actual == weights[i], f"{stage}: paragraph {i} weights {actual!r}, expected {weights[i]!r}"
        if colors is not None:
            actual = [_range(p, j, 1).getPropertyValue("CharColor") for j in range(len(value))]
            assert actual == colors[i], f"{stage}: paragraph {i} colors {actual!r}, expected {colors[i]!r}"


def _check_conversion(office, doc, before, after, weights, after_weights=None, colors=None):
    if after_weights is None:
        after_weights = weights
    undo = doc.getUndoManager()
    undo.clear()
    _assert_state("seed", doc, before, weights, colors)
    _open_deck_and_wait(office, doc.getCurrentController().getFrame())
    _assert_state("converted", doc, after, after_weights, colors)
    titles = undo.getAllUndoActionTitles()
    assert len(titles) == 1, f"Expected one conversion Undo action, got {titles!r}"
    undo.undo()
    _assert_state("undo", doc, before, weights, colors)
    undo.redo()
    _assert_state("redo", doc, after, after_weights, colors)
    return {"before": before, "after": after, "afterWeights": after_weights, "undoTitle": titles[0]}


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        controller.getFrame().activate()
        _seed(doc)
        p0 = _paras(doc)[0]
        _range(p0, 0, 1).setPropertyValue("CharWeight", BOLD)
        _range(p0, 5, 1).setPropertyValue("CharWeight", BOLD)
        _select_all(doc, controller)
        before = [P0_LINE0 + "\n" + P0_LINE1, P1]
        weights = [[PLAIN] * len(s) for s in before]
        weights[0][0] = weights[0][5] = BOLD
        return _check_conversion(office, doc, before, [s.upper() for s in before], weights)
    finally:
        _close(doc)


def _partial_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        controller.getFrame().activate()
        doc.getText().setString("xabc😀defyz")
        p = _paras(doc)[0]
        _range(p, 0, 3).setPropertyValue("CharWeight", BOLD)  # xab
        _range(p, 6, 3).setPropertyValue("CharWeight", BOLD)  # efy
        base, accent = 0x224466, 0x992255
        _range(p, 0, 10).setPropertyValue("CharColor", base)
        _range(p, 2, 5).setPropertyValue("CharColor", accent)  # boundaries differ from the bold spans
        selection = _range(p, 1, 7)  # both ends lie inside bold runs
        assert selection.getString() == "abc😀def", selection.getString()
        assert controller.select(selection), "Writer did not select the clipped range"
        weights = [[BOLD] * 3 + [PLAIN] * 3 + [BOLD] * 3 + [PLAIN]]
        colors = [[base] * 2 + [accent] * 5 + [base] * 3]
        return _check_conversion(office, doc, ["xabc😀defyz"], ["xABC😀DEFyz"], weights, colors=colors)
    finally:
        _close(doc)


def _uniform_partial_pass(office):
    """Uniform replacement may expand while the two unselected bold characters stay bold."""
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        controller.getFrame().activate()
        doc.getText().setString("Danßs je lep")
        p = _paras(doc)[0]
        _range(p, 0, 1).setPropertyValue("CharWeight", BOLD)
        _range(p, 6, 1).setPropertyValue("CharWeight", BOLD)
        selection = _range(p, 1, 4)
        assert selection.getString() == "anßs", selection.getString()
        assert controller.select(selection), "Writer did not select the uniform run"
        weights = [[BOLD] + [PLAIN] * 5 + [BOLD] + [PLAIN] * 5]
        after_weights = [[BOLD] + [PLAIN] * 6 + [BOLD] + [PLAIN] * 5]
        return _check_conversion(office, doc, ["Danßs je lep"], ["DANSSS je lep"], weights, after_weights)
    finally:
        _close(doc)


def _refusal_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        controller.getFrame().activate()
        text = doc.getText()
        text.setString("prvi")
        cursor = text.createTextCursorByRange(text.getEnd())
        text.insertControlCharacter(cursor, 0, False)
        text.insertString(cursor, "aßc", False)

        undo = doc.getUndoManager()
        undo.clear()
        _range(_paras(doc)[1], 0, 1).setPropertyValue("CharWeight", BOLD)
        text.insertString(text.getEnd(), "!", False)
        undo.undo()  # A partial edit plus rollback would destroy this user's Redo.
        _select_all(doc, controller)
        before = ["prvi", "aßc"]
        weights = [[PLAIN] * 4, [BOLD, PLAIN, PLAIN]]
        _assert_state("refusal seed", doc, before, weights)
        history = (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles())
        assert all(history), f"Expected both a user Undo and Redo before conversion, got {history!r}"
        _open_deck_and_wait(office, controller.getFrame(), refusal=LENGTH_REFUSAL)
        _assert_state("refused", doc, before, weights)
        actual = (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles())
        assert actual == history, f"Refusal changed Undo/Redo history from {history!r} to {actual!r}"
        undo.redo()
        _assert_state("user redo", doc, ["prvi", "aßc!"], [weights[0], weights[1] + [PLAIN]])
        undo.undo()
        _assert_state("user undo", doc, before, weights)
        return {"refused": before, "weights": weights, "history": history}
    finally:
        _close(doc)


def _field_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        controller.getFrame().activate()
        text = doc.getText()
        text.setString("ime kraj")
        field = doc.createInstance("com.sun.star.text.TextField.DateTime")
        field.IsFixed = True
        position = text.createTextCursor()
        assert position.goRight(4, False)
        text.insertTextContent(position, field, False)
        before = text.getString()
        assert before.startswith("ime ") and before.endswith("kraj"), before
        assert list(doc.getTextFields().createEnumeration()) == [field], "Could not seed the date field"
        _select_all(doc, controller)
        undo = doc.getUndoManager()
        history = (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles())
        assert history[0], "Expected the field insertion on the Undo stack"
        _open_deck_and_wait(office, controller.getFrame(), refusal=FIELD_REFUSAL)
        assert text.getString() == before, f"Refusal changed {before!r} to {text.getString()!r}"
        fields = list(doc.getTextFields().createEnumeration())
        assert fields == [field], f"Refusal removed or replaced the original date field: {fields!r}"
        assert (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles()) == history, history
        return {"refused": before, "field": "DateTime", "history": history}
    finally:
        _close(doc)


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {
            "writer": _writer_pass(office),
            "partial": _partial_pass(office),
            "uniformPartial": _uniform_partial_pass(office),
            "refusal": _refusal_pass(office),
            "field": _field_pass(office),
        }
    print(json.dumps(results, indent=2, default=str, ensure_ascii=False))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"serbian_writer_para: FAIL: {err}")
    print("serbian_writer_para: PASS")
