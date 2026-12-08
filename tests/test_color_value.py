"""Gate: the ApiColor value object and ApiTextPr.GetColor/SetColor(ApiColor) reach a real Writer
document as UNO `CharColor` (slice 37).

The shim now builds ApiColor from Api.HexColor/RGB/AutoColor, converts it to an [r,g,b] triple that
the native side writes as CharColor, and reads it back as an ApiColor. This proves the observable
result through UNO, not an API reply: the selected run gets the exact 0xRRGGBB colour, the neighbour
is untouched, exactly one Undo action exists, and one Undo restores the document.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "color-value"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "ABCD"
MARKER = "PASSED"
EXPECTED_RGB = 0x0A141E  # #0A141E


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _color_at(doc, start, length):
    """CharColor of the body range [start, start+length). Writer may merge adjacent same-format
    portions, so read a cursor range instead of matching a portion's whole string."""
    cursor = doc.getText().createTextCursor()
    cursor.gotoStart(False)
    cursor.goRight(start, False)
    cursor.goRight(length, True)
    return int(cursor.getPropertyValue("CharColor"))


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        cursor = text.createTextCursor()
        cursor.gotoStart(False)
        cursor.goRight(2, False)   # past "AB"
        cursor.goRight(2, True)    # select "CD"
        controller = doc.getCurrentController()
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select CD")
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: HANDSHAKE in line, timeout=30
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if text.getString() == SEED + MARKER:
                break
            time.sleep(0.25)
        assert text.getString() == SEED + MARKER, (
            f"Fixture did not append PASSED: body={text.getString()!r}"
        )

        undo = doc.getUndoManager()
        titles = undo.getAllUndoActionTitles()
        before = {
            "body": text.getString(),
            "CD": _color_at(doc, 2, 2),
            "AB": _color_at(doc, 0, 2),
        }
        if titles:
            undo.undo()
        after = {"body": text.getString(), "colors": [_color_at(doc, 0, len(SEED))]}
        report = {"beforeUndo": before, "afterUndo": after, "undoTitles": titles}
    finally:
        _close(doc)

    fail = []
    before = report["beforeUndo"]
    if before["body"] != SEED + MARKER:
        fail.append(f"body {before['body']!r} != {SEED + MARKER!r}")
    if before["CD"] is None:
        fail.append("coloured 'CD' portion not found")
    elif before["CD"] != EXPECTED_RGB:
        fail.append(f"CD CharColor {before['CD']:#x} != {EXPECTED_RGB:#x}")
    # AB must stay at Writer's "no colour" (<=0); a colour leaking here is a failure.
    if before["AB"] > 0:
        fail.append(f"AB CharColor {before['AB']:#x} leaked onto the neighbour")
    if len(report["undoTitles"]) != 1:
        fail.append(f"expected exactly one Undo action, got {report['undoTitles']!r}")
    if report["afterUndo"]["body"] != SEED:
        fail.append(f"Undo did not restore body: {report['afterUndo']['body']!r}")
    restored = report["afterUndo"]["colors"][0]
    if restored > 0:
        fail.append(f"Undo left CharColor {restored:#x} on the merged portion")
    if fail:
        raise AssertionError("; ".join(fail))
    return {
        "body": before["body"],
        "CD_CharColor": f"#{before['CD']:06X}",
        "AB_CharColor": before["AB"],
        "undoTitles": len(report["undoTitles"]),
        "restored": True,
    }


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=90) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"color_value: FAIL: {err}")
    print("color_value: PASS")
