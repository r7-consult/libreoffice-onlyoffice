"""Prove ApiDocument.InsertTextForm + ApiTextForm (MLR-67) against a real Writer document.

Pinned caller: converterToOform `CreateFields` (ToFormsConverter.js:404-414) selects a range via
`ApiParagraph.GetRange(start, end)`, calls `oContent.InsertTextForm({placeholderFromSelection:false,
keepSelectedTextInForm:false})` and then `oForm.SetPlaceholderText(str)` / `oForm.SetFormKey(str)`.

The fixture (`tests/plugins/writer-text-form`) runs the whole chain in-command and asserts the part that
is not observable afterwards (return values, the refused placeholderFromSelection, offset addressing).
This gate then reads the document through UNO and proves the OBSERVABLE result:
  1. exactly one inline content control exists, where {world} was;
  2. its visible text is the placeholder "{world}" and its Tag is the form key "WORLDKEY";
  3. the control is plain-text and shows its placeholder;
  4. the body text is otherwise unchanged;
  5. exactly one Undo action, and one Undo restores the original paragraph with no control left.

An API reply is never accepted as proof: a no-op, a wrong key, or a form at the wrong offsets all fail.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
import uno  # noqa: E402

PLUGIN = "writer-text-form"
SEED = "Hello {world} token here"
PLACEHOLDER = "{world}"
FORM_KEY = "WORLDKEY"



def _property_set(obj):
    return obj.queryInterface(uno.getTypeByName("com.sun.star.beans.XPropertySet"))


def _content_controls(doc):
    """Inline content controls in body paragraphs, with the text of the paragraph that holds each."""
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if not element.supportsService("com.sun.star.text.Paragraph"):
                continue
        except Exception:  # noqa: BLE001 - tables and other non-paragraph blocks
            continue
        paragraph_text = element.getString()
        portions = element.createEnumeration()
        while portions.hasMoreElements():
            portion = portions.nextElement()
            if portion.TextPortionType != "ContentControl":
                continue
            control = portion.ContentControl
            out.append((control, paragraph_text))
    return out


def _body_paragraphs(doc):
    """The body paragraph strings, in document order (skips tables and other non-paragraph blocks)."""
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element.getString())
        except Exception:  # noqa: BLE001
            continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        cursor = body.createTextCursor()
        body.insertString(cursor, SEED, False)
        # Extra paragraphs for the range-resolver regression (MLR-68): an astral char pair, a tab, and
        # a 40000-unit paragraph. Each is a separate body paragraph the plugin fixture reads by index.
        for extra in ("A\U0001F600B", "A\tB", "x" * 40000):
            body.insertControlCharacter(cursor, 0, False)  # 0 = PARAGRAPH_BREAK
            body.insertString(cursor, extra, False)
        paragraphs = _body_paragraphs(doc)
        if paragraphs[0] != SEED or len(paragraphs) < 4:
            raise RuntimeError(f"seed failed: {[p[:20] for p in paragraphs]!r}")
        if _content_controls(doc):
            raise RuntimeError("seed unexpectedly contains a content control")

        controller = doc.getCurrentController()
        # Caret at the document start: the plugin's range.Select() must move it without help.
        caret = body.createTextCursor()
        caret.gotoStart(False)
        if not controller.select(caret):
            raise RuntimeError("Writer did not place the caret at the start")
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

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            controls = _content_controls(doc)
            if len(controls) == 1 and _property_set(controls[0][0]).getPropertyValue("Tag") == FORM_KEY:
                break
            time.sleep(0.25)

        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        controls = _content_controls(doc)
        assert len(controls) == 1, f"expected exactly one content control, found {len(controls)}"
        control, paragraph_text = controls[0]
        props = _property_set(control)
        control_text = control.queryInterface(
            uno.getTypeByName("com.sun.star.text.XText")).getString()
        tag = props.getPropertyValue("Tag")
        showing = props.getPropertyValue("ShowingPlaceHolder")
        plain = props.getPropertyValue("PlainText")
        body_text = _body_paragraphs(doc)[0]
        titles = list(undo.getAllUndoActionTitles())

        assert control_text == PLACEHOLDER, f"control text {control_text!r}, expected {PLACEHOLDER!r}"
        assert tag == FORM_KEY, f"form Tag {tag!r}, expected {FORM_KEY!r}"
        assert showing is True, f"ShowingPlaceHolder={showing!r}, expected True"
        assert plain is True, f"PlainText={plain!r}, expected True"
        assert body_text == SEED.replace("{world}", PLACEHOLDER), \
            f"body {body_text!r} must be the seed with {PLACEHOLDER} inside the control"
        assert paragraph_text == body_text, f"control is in paragraph {paragraph_text!r}, expected {body_text!r}"
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"

        # MLR-68: the last in-command action was astralPara.GetRange(1,3).Select(); UNO must see exactly
        # the emoji selected (the old cursor-step code selected a different span).
        view_cursor = controller.getViewCursor()
        selected_text = view_cursor.getString()
        assert selected_text == "\U0001F600", f"selection {selected_text!r}, expected the emoji"

        undo.undo()
        restored = _body_paragraphs(doc)[0]
        remaining = _content_controls(doc)
        assert restored == SEED, f"one Undo left {restored!r}, expected the original {SEED!r}"
        assert not remaining, f"one Undo must remove the content control, {len(remaining)} remain"

        return {
            "controlText": control_text,
            "tag": tag,
            "showingPlaceHolder": showing,
            "plainText": plain,
            "body": body_text,
            "undoTitles": titles,
            "restored": restored,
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
        sys.exit(f"writer_text_form: FAIL: {err}")
    print("writer_text_form: PASS")
