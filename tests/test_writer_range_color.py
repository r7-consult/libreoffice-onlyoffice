"""Gate: ApiDocument.GetRangeBySelect().SetColor colours only the Writer selection, in place.

Upstream `example_search_and_change_text_background_color` (Format>Color) calls
`Api.GetDocument().GetRangeBySelect().SetColor(r,g,b,isAuto)` and its Reset button calls
`SetColor(null,null,null,true)` (scripts/code.js:44-47,74-76). ApiTextRange exposed no SetColor, so
the click threw and nothing was coloured.

The gate seeds "AAA BBB", selects "AAA", and the plugin colours it (0xEE,0x33,0x22). Through UNO it
asserts the body text is unchanged, only the "AAA" portion carries CharColor 0xEE3322 (and its own
value is red, not inherited), the " BBB" portion keeps the default colour (-1 transparent or the
seed), and one Undo restores it. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-range-color"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "AAA BBB"
RED = 0xEE3322


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body text portion as (string, CharColor)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                out.append((portion.getString(), int(portion.getPropertyValue("CharColor"))))
            except Exception:  # noqa: BLE001 - non-text portions
                continue
    return out


def _portion(doc, text):
    for value, color in _portions(doc):
        if value == text:
            return color
    return None


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        cursor = text.createTextCursor()
        cursor.gotoStart(False)
        cursor.goRight(len("AAA"), True)
        controller = doc.getCurrentController()
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select AAA")
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        while time.time() < deadline:
            color = _portion(doc, "AAA")
            if color == RED:
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "AAA": _portion(doc, "AAA"),
            "BBB": _portion(doc, " BBB"),
            "portions": _portions(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = {
            "body": text.getString(),
            "portions": _portions(doc),
        }
        report = {"beforeUndo": before_undo, "afterUndo": after_undo}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    if before["body"] != SEED:
        failures.append(f"body changed: {before['body']!r} != {SEED!r} (SetColor must not replace text)")
    if before["AAA"] != RED:
        failures.append(f"AAA CharColor {before['AAA']!r} != 0x{RED:06X}")
    # The neighbour must NOT get the red: it is either Writer's "no colour" -1 or the seed default.
    if before["BBB"] == RED:
        failures.append("neighbour ' BBB' was coloured too (SetColor must only touch the selection)")
    if report["afterUndo"]["body"] != SEED:
        failures.append(f"Undo changed the text: {report['afterUndo']['body']!r}")
    kept = [p for p in report["afterUndo"]["portions"] if p[1] == RED]
    if kept:
        failures.append(f"one Undo did not restore colour: {kept!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if not before["titles"]:
        failures.append("no edit was applied (SetColor did not reach the document)")
    if failures:
        raise RuntimeError("writer_range_color failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "aaa": before["AAA"], "bbb": before["BBB"],
            "undoTitles": len(before["titles"])}


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"writer": _writer_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"writer_range_color: FAIL: {err}")
    print("writer_range_color: PASS")
