"""Prove content-control READ + NAVIGATION (slice 55, MLR-69) through the unmodified tags flow.

The fixture (`tests/plugins/writer-content-controls`) chains the pinned upstream calls through the
LEGACY `onMethodReturn` + `Asc.plugin.info.methodName` dispatch only - no explicit callback:
    GetAllContentControls -> MoveCursorToContentControl -> SelectContentControl -> PasteText
    -> GetCurrentContentControl -> MoveCursorToContentControl -> PasteText

The gate seeds THREE content controls over UNO: two body controls (both Tag "dup", to prove a token
is not the Tag) and one table-cell control (which a body-only paragraph walk would miss). It then
reads the document back through UNO and requires the OBSERVABLE result:
  1. all three controls are listed (the table-cell control proves the supplier path);
  2. the first body control's text was replaced with REPLACED and the second with SECOND, i.e. the
     legacy chain selected and pasted into the right controls in the right order;
  3. the third/adjacent body text and the table cell control are untouched;
  4. read / select / move added ZERO Undo actions.
An API reply is never accepted as proof; a no-op or a wrong control fails every one of these.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
import uno  # noqa: E402

PLUGIN = "writer-content-controls"


def _property_set(obj):
    return obj.queryInterface(uno.getTypeByName("com.sun.star.beans.XPropertySet"))


def _text(obj):
    return obj.queryInterface(uno.getTypeByName("com.sun.star.text.XText")).getString()


def _supplier_controls(doc):
    """All content controls the document exposes (body AND table cells), via the supplier."""
    supplier = doc.queryInterface(uno.getTypeByName("com.sun.star.text.XContentControlsSupplier"))
    controls = supplier.getContentControls()
    out = []
    for i in range(controls.getCount()):
        out.append(controls.getByIndex(i))
    return out


def _insert_control(doc, text_obj, cursor, text, tag):
    """Insert one inline content control at `cursor` with visible `text` and `tag`."""
    control = doc.createInstance("com.sun.star.text.ContentControl")
    props = _property_set(control)
    props.setPropertyValue("PlainText", True)
    props.setPropertyValue("Tag", tag)
    content = control.queryInterface(uno.getTypeByName("com.sun.star.text.XTextContent"))
    text_obj.insertTextContent(cursor, content, False)
    inner = control.queryInterface(uno.getTypeByName("com.sun.star.text.XText"))
    inner.insertString(inner.createTextCursor(), text, False)


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        # Paragraph 0: control #0 then a separator; paragraph 1: control #1; paragraph 2: a table.
        c = body.createTextCursor()
        _insert_control(doc, body, c, "FIRST", "dup")
        body.insertString(c, " and ", False)
        # Move to a new paragraph for control #1.
        body.insertControlCharacter(c, 0, False)  # PARAGRAPH_BREAK
        _insert_control(doc, body, c, "SECOND-CONTROL", "dup")
        body.insertString(c, " tail", False)

        # A table with one cell holding the third control (body-only walk would miss it).
        body.insertControlCharacter(c, 0, False)
        table = doc.createInstance("com.sun.star.text.TextTable")
        table.initialize(1, 1)
        body.insertTextContent(c, table, False)
        cell = table.getCellByPosition(0, 0)
        cell_cursor = cell.getText().createTextCursor()
        _insert_control(doc, cell.getText(), cell_cursor, "CELL", "cell")

        controls = _supplier_controls(doc)
        if len(controls) != 3:
            raise RuntimeError(f"seed failed: expected 3 content controls, got {len(controls)}")

        controller = doc.getCurrentController()
        caret = body.createTextCursor()
        caret.gotoStart(False)
        if not controller.select(caret):
            raise RuntimeError("Writer did not place the caret at the document start")
        undo = doc.getUndoManager()
        undo.clear()

        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        # Poll for the EXACT final state. "SECOND-CONTROL" is a substring of the expected
        # "SECONDSECOND-CONTROL" and also present before the second paste lands, so a looser
        # predicate could read the document mid-chain. Require the fully pasted text.
        # All THREE controls (two body + the table cell), sorted.
        expected = ["CELL", "REPLACED", "SECONDSECOND-CONTROL"]
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Host command error: {errors!r}"
            texts = sorted(_text(ctrl) for ctrl in _supplier_controls(doc))
            if texts == expected:
                break
            time.sleep(0.25)
        else:
            got = sorted(_text(ctrl) for ctrl in _supplier_controls(doc))
            raise AssertionError(f"chain did not settle to {expected!r}; last read {got!r}")

        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected host command error: {errors!r}"

        # Map controls to their container text so both the body and the cell control are checked.
        by_tag = {}
        for ctrl in _supplier_controls(doc):
            tag = _property_set(ctrl).getPropertyValue("Tag")
            by_tag.setdefault(tag, []).append(_text(ctrl))
        body_controls = sorted(by_tag.get("dup", []))
        cell_controls = by_tag.get("cell", [])

        # Control #0 was replaced by "REPLACED" (SelectContentControl + PasteText). Control #1 had
        # the caret placed at its START and "SECOND" inserted there, so it reads "SECOND-CONTROL"
        # -> "SECONDSECOND-CONTROL" (MoveCursorToContentControl(isBegin=true) + PasteText).
        assert body_controls == ["REPLACED", "SECONDSECOND-CONTROL"], \
            f"body controls must read [REPLACED, SECONDSECOND-CONTROL], got {body_controls!r} (full {by_tag!r})"
        assert cell_controls == ["CELL"], f"the table-cell control must be untouched, got {cell_controls!r}"

        body_text = body.getString()
        # Assert on whole control contents (already checked above) rather than substring
        # scans: "SECOND-CONTROL" is a substring of the expected "SECONDSECOND-CONTROL", so a
        # raw "not in body_text" test would contradict the intended result. The originals that
        # must be gone are "FIRST" and a standalone "SECOND-CONTROL" control body.
        assert "REPLACED" in body_text, f"body text missing replacement: {body_text!r}"
        assert "SECOND-CONTROL" not in body_controls, \
            f"control #1 was not pasted into; originals must be replaced: {body_controls!r}"
        # The literal text immediately after control #1 must survive (" tail"). body_text also
        # contains the table cell text AFTER it, so assert adjacency, not end-of-document.
        assert "SECONDSECOND-CONTROL tail" in body_text, \
            f"neighbouring body text after control #1 changed: {body_text!r}"

        titles = list(undo.getAllUndoActionTitles())
        # Two PasteText edits are the only document changes in the chain. GetAllContentControls,
        # GetCurrentContentControl, SelectContentControl and both MoveCursorToContentControl calls
        # are read/navigation and must add ZERO undo actions, so 2 (not 4+) is the assertion.
        assert len(titles) == 2, \
            f"expected exactly 2 Undo actions (the two pastes; navigation adds none), got {titles!r}"

        print("writer_content_controls: PASS")
        print(json.dumps({
            "bodyControls": body_controls,
            "cellControls": cell_controls,
            "undoTitles": titles,
        }))
    finally:
        doc.close(False)


def main():
    with harness.checked_office(timeout=180) as office:
        _writer_pass(office)


if __name__ == "__main__":
    main()
