"""Gate: ApiDocument.InsertContent([para], isInline) accepts the optional 2nd argument.

Upstream plugins pass a boolean `isInline` as the second argument, e.g. ai's engine library
(`document.InsertContent([paragraph], true)`) and marinamoji's composerHandoff
(`doc.InsertContent([para], true)`). Before slice 15 the shim required exactly one argument and threw
`TypeError: expected one detached paragraph` on the extra boolean, so those commands failed with no
edit applied.

This gate drives the exact same shape through a fixture (detached paragraph + bold run, 2nd arg `true`)
and asserts the visible result through UNO: the run text is inserted, it kept bold, and one Undo removes
the whole insertion. A successful API reply is not accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "inline-insert"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed "


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portion(doc, text):
    """First body portion whose string is exactly ``text`` as (CharWeight, CharPosture, CharHeight)."""
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                weight = float(portion.getPropertyValue("CharWeight"))
                posture = str(getattr(portion.getPropertyValue("CharPosture"), "value",
                                      portion.getPropertyValue("CharPosture")))
                height = float(portion.getPropertyValue("CharHeight"))
            except Exception:  # noqa: BLE001 - non-text portion
                continue
            if portion.getString() == text:
                return (weight, posture, height)
    return None


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        cursor = doc.getCurrentController().getViewCursor()
        cursor.gotoEnd(False)
        doc.getUndoManager().clear()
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
            if "INLINE" in body:
                break
            time.sleep(0.25)

        before_undo = {
            "body": body,
            "run": _portion(doc, "INLINE"),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = text.getString()
        report = {"beforeUndo": before_undo, "afterUndo": after_undo}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    if before["body"] != SEED + "INLINE":
        failures.append(f"body {before['body']!r} != {SEED + 'INLINE'!r} (isInline insert not applied)")
    run = before["run"]
    if not run:
        failures.append("inserted 'INLINE' run not found")
    else:
        weight, posture, height = run
        if weight < 150.0:
            failures.append(f"INLINE CharWeight {weight} < 150 (bold lost)")
    if report["afterUndo"] != SEED:
        failures.append(f"one Undo did not restore seed: {report['afterUndo']!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if failures:
        raise RuntimeError("inline_insert failed: %s: %s" % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "run": run, "undoTitles": len(before["titles"])}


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
        sys.exit(f"inline_insert: FAIL: {err}")
    print("inline_insert: PASS")
