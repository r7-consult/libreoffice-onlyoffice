"""Gate: ApiDocument.GetRangeBySelect + ApiRange.SetTextPr format the existing Writer selection.

Upstream formatting plugins (texthighlighter, textcleaner, zotero) call
``Api.GetDocument().GetRangeBySelect()``, guard on ``GetText() !== ""``, and then
``range.SetTextPr(Api.CreateTextPr()...)``. Before this slice the host had no Writer range
object and no in-place character formatting, so every such plugin failed.

The gate seeds ``seed ALPHA beta``, selects ``ALPHA``, and the plugin applies bold + 20pt to it.
Through UNO it asserts the body text is unchanged (in-place, not a replacement), only ``ALPHA``
gained the properties, and one Undo restores the original formatting. An API reply is not proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "text-pr-range"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "seed ALPHA beta"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portion(doc, text):
    """First body portion whose string is exactly ``text`` as (weight, posture, height)."""
    for value, props in _portions(doc):
        if value == text:
            return props
    return None


def _portions(doc):
    """Every body text portion as ``(string, (CharWeight, CharPosture, CharHeight))``."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                out.append((portion.getString(), (
                    float(portion.getPropertyValue("CharWeight")),
                    str(getattr(portion.getPropertyValue("CharPosture"), "value",
                                portion.getPropertyValue("CharPosture"))),
                    float(portion.getPropertyValue("CharHeight")),
                )))
            except Exception:  # noqa: BLE001 - non-text portions
                continue
    return out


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
            selected = _portion(doc, "ALPHA")
            if selected and selected[0] >= 150.0:
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "ALPHA": _portion(doc, "ALPHA"),
            "seed": _portion(doc, "seed "),
            "beta": _portion(doc, " beta"),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        # Only undo a real edit. On the promoted OXT (negative control) nothing was applied, so the
        # stack is empty; calling undo() there would raise EmptyUndoStackException and turn a clean
        # "no edit happened" failure into an unrelated crash.
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = {
            "body": text.getString(),
            # Undo merges the formatted run back into its neighbours, so "ALPHA" may no longer be
            # its own portion; assert instead that no portion kept the applied properties.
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
        weight, posture, height = alpha
        # Exact values: the mapped subset is only bold + 20pt, so a ">= 150" or a loose height check
        # would also pass a plugin that applied a superset (e.g. bold-italic 24pt).
        if abs(weight - 150.0) > 0.01:
            failures.append(f"ALPHA CharWeight {weight} != 150")
        if abs(height - 20.0) > 0.01:
            failures.append(f"ALPHA CharHeight {height} != 20")
        if posture not in ("NONE", "FontSlant_NONE") and not str(posture).startswith("NONE"):
            failures.append(f"ALPHA CharPosture {posture!r} != NONE")
    for name in ("seed", "beta"):
        neighbour = before[name]
        if not neighbour:
            failures.append(f"unformatted {name!r} portion not found")
            continue
        weight, posture, height = neighbour
        if abs(weight - 100.0) > 0.01:
            failures.append(f"{name} CharWeight {weight} != default 100")
        if abs(height - 12.0) > 0.01:
            failures.append(f"{name} CharHeight {height} != default 12")
    if report["afterUndo"]["body"] != SEED:
        failures.append(f"Undo changed the text: {report['afterUndo']['body']!r}")
    kept = [p for p in report["afterUndo"]["portions"]
            if p[1][0] >= 150.0 or abs(p[1][2] - 20.0) <= 0.01]
    if kept:
        failures.append(f"one Undo did not restore formatting: {kept!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if not before["titles"]:
        failures.append("no edit was applied (SetTextPr did not reach the document)")
    if failures:
        raise RuntimeError("text_pr_range failed: %s: %s" % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "alpha": alpha, "seed": before["seed"], "beta": before["beta"],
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
        sys.exit(f"text_pr_range: FAIL: {err}")
    print("text_pr_range: PASS")
