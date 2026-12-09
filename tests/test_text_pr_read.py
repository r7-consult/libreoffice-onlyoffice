"""Gate: live character-property READS (slice 19) on a real Writer document.

Slice 19 adds `writer.getTextPr` (selection / paragraph mark / one child), plus
`ApiParagraph.GetElementsCount()` / `GetElement(i)` for a live paragraph, and makes the existing
`GetBold/GetItalic/GetFontSize/GetFontFamily/GetUnderline` getters report the DOCUMENT's values
instead of a detached object's last-set props. The shim is only wiring; the observable product
behaviour is that a plugin that reads formatting sees what LibreOffice actually holds.

Hooks-off build, so there is no LogTest reply and a plugin's own reads are not observable through
UNO. The fixture therefore asserts every read in-command and throws on any mismatch, then appends
the marker "PASSED". This gate proves, through UNO:
  1. the marker is present              -> every read assertion in the fixture passed;
  2. the seed portions are untouched    -> a read did not reformat/rewrite the document;
  3. exactly one Undo action ("PASSED")  -> the reads themselves opened no Undo context, and the
     single deliberate marker edit is the only change.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "text-pr-read"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "ABCD"
MARKER = "PASSED"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body text portion as (string, CharWeight, CharHeight)."""
    out = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                out.append((portion.getString(),
                            float(portion.getPropertyValue("CharWeight")),
                            float(portion.getPropertyValue("CharHeight"))))
            except Exception:  # noqa: BLE001 - non-text portions
                continue
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        # Two portions: "AB" plain, "CD" bold + 20pt so Writer keeps the boundary.
        cursor = text.createTextCursor()
        text.insertString(cursor, "AB", False)
        text.insertString(cursor, "CD", False)
        cursor.gotoStart(False)
        cursor.goRight(2, False)
        cursor.goRight(2, True)
        cursor.setPropertyValue("CharWeight", 150.0)
        cursor.setPropertyValue("CharHeight", 20.0)
        # Mixed selection for the paragraph-level/mixed read: select the whole paragraph.
        select = text.createTextCursor()
        select.gotoStart(False)
        select.gotoEnd(True)
        controller = doc.getCurrentController()
        if not controller.select(select):
            raise RuntimeError("Writer did not select the paragraph")
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        body = ""
        while time.time() < deadline:
            body = text.getString()
            if MARKER in body:
                break
            time.sleep(0.25)

        report = {
            "body": body,
            "portions": _portions(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
            "errors": [l for l in harness.read_log_lines()[mark:] if "command|error" in l],
        }
    finally:
        _close(doc)

    failures = []
    # 1. The marker proves every in-command read assertion passed.
    if MARKER not in report["body"]:
        failures.append(f"read assertions did not pass (marker {MARKER!r} absent from "
                        f"{report['body']!r}); command errors: {report['errors']!r}")
    # 2. The seed text survived; only the marker was appended.
    if not report["body"].startswith(SEED):
        failures.append(f"seed {SEED!r} not at the start of {report['body']!r} (a read rewrote text)")
    ab = [p for p in report["portions"] if p[0] == "AB"]
    cd = [p for p in report["portions"] if p[0].startswith("CD")]
    if not ab:
        failures.append(f"'AB' portion missing from {report['portions']!r}")
    else:
        if abs(ab[0][1] - 100.0) > 0.01:
            failures.append(f"'AB' CharWeight {ab[0][1]} != 100 (a read applied formatting)")
        if abs(ab[0][2] - 12.0) > 0.01:
            failures.append(f"'AB' CharHeight {ab[0][2]} != 12 (a read applied formatting)")
    if not cd:
        failures.append(f"'CD' portion missing from {report['portions']!r}")
    else:
        if abs(cd[0][1] - 150.0) > 0.01:
            failures.append(f"'CD' CharWeight {cd[0][1]} != 150 (seed formatting lost)")
        if abs(cd[0][2] - 20.0) > 0.01:
            failures.append(f"'CD' CharHeight {cd[0][2]} != 20 (seed formatting lost)")
    # 3. Reads open no Undo context: exactly the one marker edit.
    if len(report["titles"]) != 1:
        failures.append(f"expected exactly one Undo action (the marker edit), got {report['titles']!r}")
    if failures:
        raise RuntimeError("text_pr_read failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": report["body"], "portions": report["portions"],
            "undoTitles": len(report["titles"])}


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
        sys.exit(f"text_pr_read: FAIL: {err}")
    print("text_pr_read: PASS")
