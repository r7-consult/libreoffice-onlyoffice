"""Gate: Api.CreateImage + ApiParagraph.AddDrawing + ApiDocument.InsertContent insert ONE inline image.

Pinned caller (archive/adobephotoeditor/scripts/photoeditor.js:113-127, word branch):
    oParagraph = Api.CreateParagraph();
    oImage = Api.CreateImage(sUrl, nEmuWidth, nEmuHeight);   // EMU = (px/96)*914400
    oParagraph.AddDrawing(oImage);
    oDocument.InsertContent([oParagraph]);

Before this slice the shim refused images ("refused, not silently dropped"), so every plugin that
inserts a image failed. This gate seeds ``HEADTAIL`` with the caret between HEAD and TAIL, runs the
fixture (a 96x96 px data: URL image = 914400 EMU), and asserts through UNO: the body text is unchanged
(inline, not a replacement), exactly one TextGraphicObject exists, it is anchored AS_CHARACTER between
the two text runs, its size is 2540 x 2540 (1/100 mm; 914400/360), and one Undo removes it and keeps
the text. A successful API reply is not accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-image-insert"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "HEADTAIL"
# 96 px at 96 dpi -> 914400 EMU -> 1/100 mm = 914400/360 = 2540.
SIZE_100MM = 2540


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _portions(doc):
    """Every body portion as (TextPortionType, text) in document order."""
    out = []
    for paragraph in doc.getText().createEnumeration():
        try:
            enum = paragraph.createEnumeration()
        except Exception:  # noqa: BLE001 - non-text block
            continue
        while enum.hasMoreElements():
            portion = enum.nextElement()
            try:
                kind = str(portion.getPropertyValue("TextPortionType"))
            except Exception:  # noqa: BLE001 - non-text portion
                kind = "?"
            out.append((kind, portion.getString()))
    return out


def _frame(doc):
    """(anchorType, width, height) of the single graphic object, or None when there is not exactly one."""
    objects = doc.getGraphicObjects()
    if objects.getCount() != 1:
        return None
    name = objects.getElementNames()[0]
    graphic = objects.getByName(name)
    return (
        str(getattr(graphic.getPropertyValue("AnchorType"), "value",
                    graphic.getPropertyValue("AnchorType"))),
        int(graphic.getPropertyValue("Width")),
        int(graphic.getPropertyValue("Height")),
    )


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        cursor = text.createTextCursor()
        text.insertString(cursor, SEED, False)
        # Collapse the caret between HEAD and TAIL, then make the view cursor carry it so the
        # fixture inserts at that point (InsertContent clones the view cursor).
        cursor.gotoStart(False)
        cursor.goRight(len("HEAD"), False)
        view = doc.getCurrentController().getViewCursor()
        view.gotoStart(False)
        view.goRight(len("HEAD"), False)
        doc.getUndoManager().clear()
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        graphic = None
        while time.time() < deadline:
            graphic = _frame(doc)
            if graphic is not None:
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "portions": _portions(doc),
            "graphic": graphic,
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        # Only undo a real edit; an empty stack (negativecontrol / refused) must not turn into a crash.
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = {
            "body": text.getString(),
            "count": doc.getGraphicObjects().getCount(),
        }
        report = {"beforeUndo": before_undo, "afterUndo": after_undo, "seed": SEED}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    if before["body"] != SEED:
        failures.append(f"body changed: {before['body']!r} != {SEED!r} (image must be inline, not replace text)")
    graphic = before["graphic"]
    if graphic is None:
        failures.append(f"expected exactly one graphic object, saw {before['body']!r} portions={before['portions']!r} titles={before['titles']!r}")
    else:
        anchor, width, height = graphic
        if "AS_CHARACTER" not in anchor:
            failures.append(f"anchor {anchor!r} is not AS_CHARACTER (image must be inline)")
        # +-1 tolerance: EMU -> 1/100 mm rounding, not a looser layout claim.
        if abs(width - SIZE_100MM) > 1:
            failures.append(f"Width {width} != {SIZE_100MM} (1/100 mm)")
        if abs(height - SIZE_100MM) > 1:
            failures.append(f"Height {height} != {SIZE_100MM} (1/100 mm)")
    # The frame must sit BETWEEN HEAD and TAIL, not appended or prepended.
    kinds = [k for (k, _) in before["portions"]]
    if "Frame" not in kinds:
        failures.append(f"no Frame portion in {before['portions']!r}")
    else:
        idx = kinds.index("Frame")
        head_ok = any(t == "HEAD" for (k, t) in before["portions"][:idx])
        tail_ok = any(t == "TAIL" for (k, t) in before["portions"][idx + 1:])
        if not (head_ok and tail_ok):
            failures.append(f"frame not between HEAD and TAIL: {before['portions']!r}")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if report["afterUndo"]["count"] != 0:
        failures.append(f"one Undo did not remove the image: count {report['afterUndo']['count']}")
    if report["afterUndo"]["body"] != SEED:
        failures.append(f"one Undo changed the text: {report['afterUndo']['body']!r}")
    if failures:
        raise RuntimeError("writer_image_insert failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "graphic": graphic, "portions": before["portions"],
            "undoTitles": len(before["titles"])}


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
        sys.exit(f"writer_image_insert: FAIL: {err}")
    print("writer_image_insert: PASS")
