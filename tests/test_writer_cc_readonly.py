"""Gate: content-control READS work under document.read alone; live-caret navigation and edits are refused.

Moving the live view cursor is NOT provably side-effect free in Writer: moving the caret out of a table
cell with pending number recognition can apply the cell format/value, append an Undo action and set the
modified flag with no user input (LO 25.8.7.3). Matching ONLYOFFICE's read-granted navigation would let a
`document.read` plugin re-target the user's next edit. So `SelectContentControl` / `MoveCursorToContentControl`
stay edit-gated alongside `PasteText`, and only pure readers run under `document.read`.

Under a plugin whose `config.json` grants **only** `document.read`, this gate proves:

  1. `GetAllContentControls` and `GetCurrentContentControl` SUCCEED (no `PermissionDenied`).
  2. `MoveCursorToContentControl`, `SelectContentControl` and `PasteText` are REFUSED with
     `protocol|denied|...|needs document.edit`.
  3. The seeded control text is UNCHANGED and the Undo stack is EMPTY - the refused calls wrote nothing.

A host that read-granted navigation fails (2); a host that let PasteText through fails (2) and (3).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
import uno  # noqa: E402

PLUGIN = "writer-cc-readonly"


def _property_set(obj):
    return obj.queryInterface(uno.getTypeByName("com.sun.star.beans.XPropertySet"))


def _text(obj):
    return obj.queryInterface(uno.getTypeByName("com.sun.star.text.XText")).getString()


def _supplier_controls(doc):
    supplier = doc.queryInterface(uno.getTypeByName("com.sun.star.text.XContentControlsSupplier"))
    controls = supplier.getContentControls()
    return [controls.getByIndex(i) for i in range(controls.getCount())]


def _insert_control(doc, text_obj, cursor, text, tag):
    control = doc.createInstance("com.sun.star.text.ContentControl")
    props = _property_set(control)
    props.setPropertyValue("PlainText", True)
    props.setPropertyValue("Tag", tag)
    content = control.queryInterface(uno.getTypeByName("com.sun.star.text.XTextContent"))
    text_obj.insertTextContent(cursor, content, False)
    inner = control.queryInterface(uno.getTypeByName("com.sun.star.text.XText"))
    inner.insertString(inner.createTextCursor(), text, False)
    return control


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        c = body.createTextCursor()
        control = _insert_control(doc, body, c, "SEEDED", "ro")
        body.insertString(c, " tail", False)

        seeded = [_text(ctrl) for ctrl in _supplier_controls(doc)]
        if seeded != ["SEEDED"]:
            raise RuntimeError(f"seed failed: expected ['SEEDED'], got {seeded!r}")

        controller = doc.getCurrentController()
        # Put the view caret INSIDE the control (its own XText story) so GetCurrentContentControl
        # resolves to it: currentControlToken tests whether the view cursor is within the control
        # range. This makes the reader's "real data" proof (PasteText payload current=cc1) deterministic.
        inner = control.queryInterface(uno.getTypeByName("com.sun.star.text.XText"))
        caret = inner.createTextCursor()
        caret.gotoStart(False)
        if not controller.select(caret):
            raise RuntimeError("Writer did not place the caret inside the control")
        undo = doc.getUndoManager()
        undo.clear()

        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=90
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        # Pure readers must NOT be refused (they change nothing). Checked before the gated waits so a
        # denied reader is reported as such, not as a missing gated denial.
        for reader in ("GetAllContentControls", "GetCurrentContentControl"):
            assert not any(
                f"|protocol|denied|{PLUGIN}|executeMethod|{reader}|" in line
                for line in harness.read_log_lines()[mark:]
            ), f"{reader} must be allowed under document.read, but it was denied"

        # Each gated method must be refused, and the denial line records the arguments the fixture built
        # from the reader replies. That proves both readers returned real data (the single seeded control's
        # token), not []/undefined: GetAll -> Move/Select token; GetCurrent -> PasteText payload.
        for gated, tail in (
            ("MoveCursorToContentControl", '|["cc1",true]|needs document.edit'),
            ("SelectContentControl", '|["cc1"]|needs document.edit'),
            ("PasteText", '|["current=cc1"]|needs document.edit'),
        ):
            refusal = harness.wait_for_new_log(
                mark,
                lambda line, m=gated, t=tail: (
                    f"|protocol|denied|{PLUGIN}|executeMethod|{m}" in line and t in line
                ),
                timeout=60,
            )
            assert refusal, (
                f"{gated} was not refused as expected (want ...{gated}{tail}); "
                f"log tail={harness.read_log_lines()[mark:][-10:]!r}"
            )

        # The refused calls wrote nothing: control text unchanged, neighbour text intact, Undo empty.
        final = [_text(ctrl) for ctrl in _supplier_controls(doc)]
        assert final == ["SEEDED"], f"read navigation must not change the document, got {final!r}"
        assert body.getString() == "SEEDED tail", \
            f"the document text must be unchanged, got {body.getString()!r}"
        titles = list(undo.getAllUndoActionTitles())
        assert not titles, f"a read-only plugin must not create Undo actions, got {titles!r}"

        print("writer_cc_readonly: PASS")
    finally:
        doc.close(False)


def main():
    with harness.checked_office(timeout=180) as office:
        _writer_pass(office)


if __name__ == "__main__":
    main()
