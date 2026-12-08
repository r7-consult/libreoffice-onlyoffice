"""Gate: ApiTextPr.SetUnderline reaches Writer's CharUnderline on the live selection.

Upstream underline plugins (texthighlighter, zotero, styletemplates) build
``Api.CreateTextPr().SetUnderline(true)`` and hand it to ``SetTextPr``. Before this slice
``SetUnderline`` did not exist, so the shim threw and the formatting was lost.

The gate seeds ``seed ALPHA beta``, selects ``ALPHA`` through UNO, and the plugin underlines it via
``GetRangeBySelect()`` + ``SetTextPr(Api.CreateTextPr().SetUnderline(true))``. Through UNO it asserts
the text is unchanged (in-place), ``ALPHA`` gained ``CharUnderline`` while its neighbours did not,
and one Undo restores the original. An API reply is not accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "text-underline"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed ALPHA beta"
UNDERLINE_NONE = 0


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body text portion as (string, CharUnderline, CharWeight)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portions = paragraphs.nextElement().createEnumeration()
        while portions.hasMoreElements():
            portion = portions.nextElement()
            try:
                out.append((portion.getString(),
                            int(portion.getPropertyValue("CharUnderline")),
                            float(portion.getPropertyValue("CharWeight")))
                           )
            except Exception:  # noqa: BLE001 - non-text portions (tables, etc.)
                continue
    return out


def _portion(doc, text):
    for value, underline, weight in _portions(doc):
        if value == text:
            return (underline, weight)
    return None


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        cursor = text.createTextCursor()
        cursor.gotoStart(False)
        cursor.goRight(len("seed "), False)
        cursor.goRight(len("ALPHA"), True)
        controller = doc.getCurrentController()
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select ALPHA")
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        while time.time() < deadline:
            alpha = _portion(doc, "ALPHA")
            if alpha and alpha[0] != UNDERLINE_NONE:
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "ALPHA": _portion(doc, "ALPHA"),
            "seed": _portion(doc, "seed "),
            "beta": _portion(doc, " beta"),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        # Skip undo on an empty stack: the negative control applies nothing and undo() would raise.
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
        failures.append(f"body changed: {before['body']!r} != {SEED!r} (SetTextPr must not replace text)")
    alpha = before["ALPHA"]
    if not alpha:
        failures.append("formatted 'ALPHA' portion not found")
    else:
        underline, weight = alpha
        # Single underline is FontUnderline.SINGLE == 1; DOUBLE is 2 and NONE is 0.
        if underline != 1:
            failures.append(f"ALPHA CharUnderline {underline} != 1 (single)")
        if abs(weight - 100.0) > 0.01:
            failures.append(f"ALPHA CharWeight {weight} != default 100 (underline must not bold)")
    for name in ("seed", "beta"):
        neighbour = before[name]
        if not neighbour:
            failures.append(f"unformatted {name!r} portion not found")
            continue
        if neighbour[0] != UNDERLINE_NONE:
            failures.append(f"{name} CharUnderline {neighbour[0]} leaked from ALPHA")
    if report["afterUndo"]["body"] != SEED:
        failures.append(f"Undo changed the text: {report['afterUndo']['body']!r}")
    kept = [p for p in report["afterUndo"]["portions"] if p[1] != UNDERLINE_NONE]
    if kept:
        failures.append(f"one Undo did not clear the underline: {kept!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")

    if failures:
        raise RuntimeError("text_underline failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": report["beforeUndo"]["body"], "run": report["beforeUndo"]["ALPHA"],
            "neighbours": [report["beforeUndo"]["seed"], report["beforeUndo"]["beta"]],
            "undoTitles": len(report["beforeUndo"]["titles"])}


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
        sys.exit(f"text_underline: FAIL: {err}")
    print("text_underline: PASS")
