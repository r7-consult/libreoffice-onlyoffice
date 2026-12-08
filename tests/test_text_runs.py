"""Gate: Writer text runs (Api.CreateRun / CreateTextPr / AddElement) keep their character properties.

Upstream Writer plugins build rich text with `Api.CreateRun()` + `SetBold/SetItalic/SetFontSize` +
`ApiParagraph.AddElement(run)` + `ApiDocument.InsertContent([p])`. Before this slice the host had no
run object and no character-property application at all, so any such plugin degraded to plain text.

The gate seeds ``seed ``, then a plugin inserts a paragraph made of a bold+italic+20pt run "RAN"
followed by plain text "TAIL". It reads the result back through UNO: the visible body text, the
character properties of the run's substring, that the TAIL after it stays plain, and that a single
Undo removes the whole inserted block. A successful API reply is not accepted as proof.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "text-runs"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed "


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body text portion as (text, CharWeight, CharPosture, CharHeight)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        portions = paragraph.createEnumeration()
        while portions.hasMoreElements():
            portion = portions.nextElement()
            try:
                weight = portion.getPropertyValue("CharWeight")
                posture = portion.getPropertyValue("CharPosture")
                height = portion.getPropertyValue("CharHeight")
            except Exception:  # noqa: BLE001 - non-text portions (tables, etc.)
                continue
            # CharPosture is a com.sun.star.awt.FontSlant enum, not a number; compare it by name.
            posture_name = getattr(posture, "value", str(posture))
            out.append((portion.getString(), float(weight), str(posture_name), float(height)))
    return out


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

        import time
        deadline = time.time() + 45
        body = ""
        while time.time() < deadline:
            body = doc.getText().getString()
            if "TAIL" in body:
                break
            time.sleep(0.25)
        portions = _portions(doc)
        titles = doc.getUndoManager().getAllUndoActionTitles()
        doc.getUndoManager().undo()
        after_undo = doc.getText().getString()
        report = {"body": body, "portions": portions, "undoTitles": titles, "afterUndo": after_undo}
    finally:
        _close(doc)

    failures = []
    if report["body"] != SEED + "RANTAIL":
        failures.append(f"body {report['body']!r} != {SEED + 'RANTAIL'!r}")
    run = [p for p in report["portions"] if p[0] == "RAN"]
    if not run:
        failures.append("run text 'RAN' not found")
    else:
        _, weight, posture, height = run[0]
        if weight < 150.0:
            failures.append(f"run CharWeight {weight} < 150")
        if not posture.upper().startswith("ITALIC"):
            failures.append("run CharPosture is not italic")
        if abs(height - 20.0) > 0.01:
            failures.append(f"run CharHeight {height} != 20")
    tail = [p for p in report["portions"] if p[0] == "TAIL"]
    if not tail:
        failures.append("plain TAIL text not found")
    else:
        _, tw, tp, _ = tail[0]
        if tw >= 150.0:
            failures.append(f"TAIL CharWeight {tw} leaked from the run")
        if tp.upper().startswith("ITALIC"):
            failures.append(f"TAIL CharPosture {tp} leaked from the run")
    if report["afterUndo"] != SEED:
        failures.append(f"one Undo did not restore seed: {report['afterUndo']!r}")
    if failures:
        raise RuntimeError("text_runs failed: %s: %s" % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": report["body"], "run": run[0], "tail": tail[0], "undoTitles": len(report["undoTitles"])}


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
        sys.exit(f"text_runs: FAIL: {err}")
    print("text_runs: PASS")
