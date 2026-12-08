"""Gate: ApiParagraph.AddElement(element, nPos) on a LIVE paragraph inserts before child nPos.

Upstream is AddElement(oElement, nPos) (word/apiBuilder.js:11484): nPos undefined appends before the
paragraph end; a numeric nPos splices BEFORE the child at that index (Add_ToContent, :11494-11501).
Before slice 16 the shim refused any indexed paragraph ("can only add a run to a detached paragraph"),
so a plugin that positions a run mid-paragraph failed with no edit.

This gate seeds one paragraph of two portions -- plain "AB" then underlined "CD" (Writer keeps the
boundary because the formatting differs) -- inserts a bold "XY" at child index 1, and asserts through
UNO: body `ABXYCD`, `XY` bold while `AB`/`CD` keep their own weights, exactly one Undo, and one Undo
restores `ABCD`. A successful API reply is not accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paragraph-index-insert"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "ABCD"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body portion as (text, CharWeight) in document order."""
    out = []
    for paragraph in doc.getText().createEnumeration():
        try:
            enum = paragraph.createEnumeration()
        except Exception:  # noqa: BLE001 - non-text block
            continue
        while enum.hasMoreElements():
            portion = enum.nextElement()
            try:
                weight = float(portion.getPropertyValue("CharWeight"))
            except Exception:  # noqa: BLE001 - non-text portion
                continue
            out.append((portion.getString(), weight))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        # Two portions: "AB" plain, then "CD" underlined so Writer does not merge them into one portion.
        cursor = text.createTextCursor()
        text.insertString(cursor, "AB", False)
        text.insertString(cursor, "CD", False)
        cursor.gotoStart(False)
        cursor.goRight(2, False)
        cursor.goRight(2, True)
        cursor.setPropertyValue("CharUnderline", 1)  # FontUnderline.SINGLE
        doc.getUndoManager().clear()
        view = doc.getCurrentController().getViewCursor()
        view.gotoEnd(False)
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        body = ""
        while time.time() < deadline:
            body = text.getString()
            if body != SEED:
                break
            time.sleep(0.25)

        before_undo = {
            "body": body,
            "portions": _portions(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = text.getString()
        report = {"beforeUndo": before_undo, "afterUndo": after_undo, "seed": SEED}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    portions = before["portions"]
    body = before["body"]
    # The seed is two portions AB + CD; a bold XY inserted at index 1 must give AB XY CD, body ABXYCD.
    xy = [w for (t, w) in portions if t == "XY"]
    ab = [w for (t, w) in portions if t == "AB"]
    cd = [w for (t, w) in portions if t == "CD"]
    if body != "ABXYCD":
        failures.append(f"body {body!r} != 'ABXYCD' (index insert not applied mid-paragraph)")
    if not xy:
        failures.append(f"inserted 'XY' portion not found in {portions!r}")
    elif xy[0] < 150.0:
        failures.append(f"XY CharWeight {xy[0]} < 150 (bold lost)")
    if ab and ab[0] >= 150.0:
        failures.append(f"AB CharWeight {ab[0]} >= 150 (formatting leaked before the insert)")
    if cd and cd[0] >= 150.0:
        failures.append(f"CD CharWeight {cd[0]} >= 150 (formatting leaked after the insert)")
    if report["afterUndo"] != SEED:
        failures.append(f"one Undo did not restore {SEED!r}: {report['afterUndo']!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if failures:
        raise RuntimeError("paragraph_index_insert failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": body, "portions": portions, "undoTitles": len(before["titles"])}


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"writer": _writer_pass(office)}
    print(json.dumps(results, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"paragraph_index_insert: FAIL: {err}")
    print("paragraph_index_insert: PASS")
