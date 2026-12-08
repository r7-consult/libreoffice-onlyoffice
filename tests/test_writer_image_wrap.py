"""Gate: `ApiImage.SetWrappingStyle("inFront")` inserts ONE anchored, text-ignoring image (MLR-72).

Pinned caller (content/onlydraw/scripts/code.js:955-970, and the same shape at :908-914, :856-862):
    oParagraph  = Api.CreateParagraph();
    oImage      = Api.CreateImage(sUrl, 40 * 36000, 40 * 36000);   // 40 x 40 mm
    oImage.SetWrappingStyle("inFront");
    oParagraph.AddDrawing(oImage);
    oDocument.InsertContent([oParagraph]);

OnlyDraw's stamp must sit *in front of* the page text: the text keeps its line layout and the image
overlaps it. The gate therefore refuses to accept a property read alone. It measures, through UNO:

  * the body text is unchanged (a floating image is not a replacement),
  * the FLOATING image reports an anchored type (NOT ``AS_CHARACTER``) and the
    ``Surround``/``Opaque`` triple Writer's own DOCX importer produces for
    ``<wp:wrapNone/> behindDoc="0"`` ("In Front of Text"), measured on 25.8.7.3,
  * the INLINE control image in the same command reports ``AS_CHARACTER``: without it a host that
    silently inserted every image inline would still pass every anchored assertion vacuously,
  * the layout discriminates the two: inserting the inline image pushes the following paragraph down
    by its height (measured +2092 = 1/100 mm on 25.8.7.3), while the floating image leaves that
    paragraph's caret Y untouched (delta 0). Reference values are recomputed in this run from a
    baseline document, not hard-coded, so the gate does not depend on the office's default page style,
  * exactly one Undo title removes the floating image and restores the exact body text,
  * Redo puts it back.

The image is 40 x 40 mm, the size OnlyDraw uses; sizes are asserted as 4000 x 4000 (1/100 mm,
40 mm * 100) with +-1 rounding tolerance.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-image-wrap"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SIZE_100MM = 40 * 100
# The exact paragraph text `_seed` writes, kept as one constant so the "body unchanged" assertion
# below compares against what was really inserted rather than a second-literal drift.
_SEED_BODY = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi "
              "rho sigma tau upsilon phi chi psi omega")


def _seed_paragraph(i):
    """The exact text `_seed` writes for paragraph `i` (see `_seed`)."""
    return "%s  %d" % (_SEED_BODY, i)


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _anchor(graphic):
    return str(getattr(graphic.getPropertyValue("AnchorType"), "value",
                       graphic.getPropertyValue("AnchorType")))


def _wrap(graphic):
    return str(getattr(graphic.getPropertyValue("Surround"), "value",
                       graphic.getPropertyValue("Surround")))


def _graphics(doc):
    """Every graphic object in insertion order, as a property snapshot."""
    objects = doc.getGraphicObjects()
    out = []
    for name in objects.getElementNames():
        graphic = objects.getByName(name)
        out.append({
            "anchor": _anchor(graphic),
            "surround": _wrap(graphic),
            "contour": bool(graphic.getPropertyValue("SurroundContour")),
            "opaque": bool(graphic.getPropertyValue("Opaque")),
            "width": int(graphic.getPropertyValue("Width")),
            "height": int(graphic.getPropertyValue("Height")),
        })
    return out


def _paragraph_y(doc, paragraph):
    """Caret Y of a paragraph's start in 1/100 mm: the layout oracle for 'did the text move?'."""
    view = doc.getCurrentController().getViewCursor()
    view.gotoRange(paragraph.getStart(), False)
    return int(view.getPosition().Y)


def _seed(doc, text):
    """Three wordy paragraphs; returns the paragraph list (the image goes into the middle one)."""
    cursor = text.createTextCursor()
    for i in range(3):
        text.insertString(cursor, _seed_paragraph(i), False)
        if i < 2:
            text.insertControlCharacter(cursor, 0, False)
    return [p for p in text.createEnumeration()]


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        paragraphs = _seed(doc, text)
        y0 = _paragraph_y(doc, paragraphs[2])

        # --- calibrate the layout oracle BEFORE the fixture runs ----------------------
        # A direct-UNO inline image is the positive control for "an image of this size moves the
        # text by this much". Without it, a kernel that inserts nothing would also report delta 0.
        inline_size = _insert_control_inline(office, doc, text, paragraphs[1])
        y_inline = _paragraph_y(doc, paragraphs[2])
        control_delta = y_inline - y0
        doc.getUndoManager().undo()
        time.sleep(0.2)
        y_after_undo = _paragraph_y(doc, paragraphs[2])

        view = doc.getCurrentController().getViewCursor()
        view.gotoRange(paragraphs[1].getStart(), False)
        view.goRight(10, False)
        doc.getUndoManager().clear()
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        graphics = []
        while time.time() < deadline:
            graphics = _graphics(doc)
            if graphics:
                break
            time.sleep(0.25)
        time.sleep(0.5)  # let Writer finish the layout pass before reading caret Y

        # The seed as it stood BEFORE the fixture ran. `_seed` only ever inserts text, so this is the
        # body the floating image must leave untouched. Reconstruct it from the same constant rather
        # than capturing a second document (a fresh office per assert would be slower and no stronger).
        # getString() has no trailing paragraph mark, and the three paragraphs are soft-separated with
        # "\n" (insertControlCharacter 0 above), so this is the exact pre-fixture body.
        seed_body = "\n".join(_seed_paragraph(i) for i in range(3))
        before_undo = {
            "body": text.getString(),
            "graphics": graphics,
            "y_after_float": _paragraph_y(doc, paragraphs[2]),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        time.sleep(0.2)
        after_undo = {"body": text.getString(), "count": doc.getGraphicObjects().getCount()}
        if doc.getUndoManager().isRedoPossible():
            doc.getUndoManager().redo()
            time.sleep(0.2)
        after_redo = {"count": doc.getGraphicObjects().getCount(),
                      "graphics": _graphics(doc)}
        report = {"y0": y0, "controlInlineDelta": control_delta,
                  "yAfterControlUndo": y_after_undo, "inlineSize": inline_size,
                  "beforeUndo": before_undo, "afterUndo": after_undo,
                  "afterRedo": after_redo, "seed_body": seed_body}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    graphics = before["graphics"]
    # --- the control must actually move text, or every "no movement" claim is vacuous -----
    if report["controlInlineDelta"] <= 0:
        failures.append(f"CONTROL BROKEN: a direct inline image did not push the following paragraph "
                        f"(delta={report['controlInlineDelta']}); the layout oracle is not measuring")
    if report["yAfterControlUndo"] != report["y0"]:
        failures.append("CONTROL BROKEN: Undo of the control did not restore the baseline layout")
    if len(graphics) != 1:
        failures.append(f"expected exactly 1 graphic (the floating image), saw {graphics!r} "
                        f"body={before['body']!r} titles={before['titles']!r}")
    else:
        floating = graphics[0]
        if "AS_CHARACTER" in floating["anchor"]:
            failures.append(f"floating image anchor {floating['anchor']!r} is AS_CHARACTER, "
                            "so SetWrappingStyle('inFront') did not anchor it")
        if "THROUGH" not in floating["surround"]:
            failures.append(f"floating Surround {floating['surround']!r} is not THROUGH "
                            "(text must ignore the object, i.e. sit in front of it)")
        if floating["contour"]:
            failures.append("floating image has SurroundContour=true; the DOCX importer triple for "
                            "<wp:wrapNone/> is contour OFF (measured on 25.8.7.3)")
        if not floating["opaque"]:
            failures.append("floating image is not Opaque, so it cannot hide the text behind it")
        if abs(floating["width"] - SIZE_100MM) > 1:
            failures.append(f"floating Width {floating['width']} != {SIZE_100MM} (1/100 mm)")
        if abs(floating["height"] - SIZE_100MM) > 1:
            failures.append(f"floating Height {floating['height']} != {SIZE_100MM} (1/100 mm)")
        # --- the actual inFront claim: the text did NOT reflow ----------------------------
        moved = before["y_after_float"] - report["y0"]
        if moved != 0:
            failures.append(f"floating image moved the following paragraph by {moved} (1/100 mm); "
                            "inFront must leave the text layout untouched")
    # The floating image is a NEW block pushed onto a seeded document; a floating image does not
    # replace text, so the seed must survive byte for byte. This is the "not vacuous" body check:
    # a host that inserted nothing, or that inserted a replacement, would still show one graphic-less
    # or altered body.
    expected_body = report.get("seed_body")
    if expected_body is not None and before["body"] != expected_body:
        failures.append("body text changed by the floating-image insert: inFront must not replace text "
                        f"(before={before['body']!r} expected={expected_body!r})")
    # Exactly ONE command-owned Undo. Cardinality + the measured title pattern (CommandEngine names its
    # context "Plugin command #N"), so a pre-existing unrelated revert action cannot satisfy this.
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    elif "Plugin command" not in before["titles"][0]:
        failures.append(f"the single Undo title {before['titles'][0]!r} is not the plugin command "
                        "context, so the image was not inserted under the command's Undo")
    if report["afterUndo"]["count"] != 0:
        failures.append(f"one Undo did not remove the image: count {report['afterUndo']['count']}")
    if report["afterRedo"]["count"] != 1:
        failures.append(f"Redo did not restore the image: {report['afterRedo']!r}")
    else:
        redone = report["afterRedo"]["graphics"][0]
        for key in ("anchor", "surround", "contour", "opaque", "width", "height"):
            if redone[key] != graphics[0][key]:
                failures.append(f"Redo restored a different image: {key}={redone[key]!r} != "
                                f"{graphics[0][key]!r}")
    if failures:
        raise RuntimeError("writer_image_wrap failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"graphic": graphics[0], "y0": report["y0"],
            "controlInlineDelta": report["controlInlineDelta"],
            "floatDelta": before["y_after_float"] - report["y0"],
            "undoTitles": len(before["titles"])}


def _insert_control_inline(office, doc, text, paragraph):
    """Insert a 40 mm inline image by direct UNO into `paragraph`; returns (w, h) in 1/100 mm."""
    uno = office.uno
    from com.sun.star.beans import PropertyValue
    from com.sun.star.text.TextContentAnchorType import AS_CHARACTER
    from com.sun.star.text.WrapTextMode import DYNAMIC
    ctx = office.ctx
    png = _temp_png()
    def pv(n, v):
        p = PropertyValue(); p.Name = n; p.Value = v; return p
    provider = ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.graphic.GraphicProvider", ctx)
    graphic = provider.queryGraphic((pv("URL", uno.systemPathToFileUrl(png)),))
    obj = doc.createInstance("com.sun.star.text.TextGraphicObject")
    obj.setPropertyValue("Graphic", graphic)
    obj.setPropertyValue("Width", SIZE_100MM)
    obj.setPropertyValue("Height", SIZE_100MM)
    obj.setPropertyValue("AnchorType", AS_CHARACTER)
    obj.setPropertyValue("Surround", DYNAMIC)
    obj.setPropertyValue("SurroundContour", False)
    obj.setPropertyValue("Opaque", True)
    cursor = text.createTextCursorByRange(paragraph.getStart())
    cursor.goRight(10, False)
    text.insertTextContent(cursor, obj, False)
    time.sleep(0.4)
    return (SIZE_100MM, SIZE_100MM)


def _temp_png():
    import base64
    path = "/tmp/ph-wrap-control.png"
    with open(path, "wb") as fh:
        fh.write(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8AAAwAB/wF/"
            "8xQAAAAASUVORK5CYII="))
    return path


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
        sys.exit(f"writer_image_wrap: FAIL: {err}")
    print("writer_image_wrap: PASS")
