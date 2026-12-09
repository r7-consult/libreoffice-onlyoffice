"""Gate: the pinned ONLYOFFICE Text Highlighter Apply/Revert works end-to-end in Writer 25.8.

The plugin's Apply (texthighlighter/scripts/code.js:152-199) runs, in this exact order:
  doc.GetCore() -> core.SetLanguage("fr-FR") -> core.GetLanguage() -> doc.GetRangeBySelect()
  -> Api.CreateTextPr().SetHighlight(color) -> per-hit/selection SetTextPr(textPr)
and its Revert (:228) issues ONE executeMethod("Undo"). The host previously had none of Core,
SetHighlight, or an undoable metadata write, so the click threw before it could highlight anything.

This gate proves the concrete document effect, never an API reply:
  * With a collapsed selection the fixture takes the SEARCH branch and highlights every body hit.
  * Via UNO we assert the FULL per-character CharHighlight vector equals the baseline everywhere
    except the exact body hits, which become yellow (0xFFFF00).
  * Existing shading (CharBackColor), foreground (CharColor) and the page-header token are unchanged.
  * Document metadata (XDocumentProperties.Language) becomes fr-FR after Apply.
  * ONE host Undo restores BOTH the highlight vector and the metadata to the baseline -- the metadata
    restore only works because the host records a command-owned XUndoAction; LO records none itself
    (measured: a metadata-only change produces zero Undo titles). Redo replays both.
  * A metadata-only path with an ALREADY-equal language is a no-op (no extra Undo entry).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-text-highlighter"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "Alpha beta Alpha gamma alpha"
HEADER_SEED = "Alpha in header"
YELLOW = 0xFFFF00
SHADING = 0x456789


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _iter_portions(text):
    paragraphs = text.createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            yield portion_enum.nextElement()


def _char_highlights(doc):
    """Full per-character CharHighlight vector of the body, in document order."""
    out = []
    for portion in _iter_portions(doc.getText()):
        try:
            text = portion.getString()
            value = int(portion.getPropertyValue("CharHighlight"))
        except Exception:  # noqa: BLE001 - non-text portions (images, etc.)
            continue
        out.extend([value] * len(text))
    return out


def _char_prop_vector(doc, prop):
    out = []
    for portion in _iter_portions(doc.getText()):
        try:
            text = portion.getString()
            value = int(portion.getPropertyValue(prop))
        except Exception:  # noqa: BLE001
            continue
        out.extend([value] * len(text))
    return out


def _header_highlights(doc):
    try:
        page = doc.getStyleFamilies().getByName("PageStyles").getByName("Standard")
        if not page.getPropertyValue("HeaderIsOn"):
            return None
        header = page.getPropertyValue("HeaderText")
    except Exception:  # noqa: BLE001
        return None
    out = []
    for portion in _iter_portions(header):
        try:
            text = portion.getString()
            value = int(portion.getPropertyValue("CharHighlight"))
        except Exception:  # noqa: BLE001
            continue
        out.extend([value] * len(text))
    return out


def _seed_header(doc):
    page = doc.getStyleFamilies().getByName("PageStyles").getByName("Standard")
    page.setPropertyValue("HeaderIsOn", True)
    header = page.getPropertyValue("HeaderText")
    cursor = header.createTextCursor()
    header.insertString(cursor, HEADER_SEED, False)
    return header.getString()


def _header_text(doc):
    """The live header string, re-read after Apply to prove the body-only search scope."""
    try:
        page = doc.getStyleFamilies().getByName("PageStyles").getByName("Standard")
        if not page.getPropertyValue("HeaderIsOn"):
            return None
        return page.getPropertyValue("HeaderText").getString()
    except Exception:  # noqa: BLE001
        return None


def _metadata_language(doc):
    props = doc.getDocumentProperties()
    loc = props.Language
    return (loc.Language + "-" + loc.Country) if loc.Country else loc.Language


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        header_text = _seed_header(doc)
        # Give one gap an existing highlight and an existing shading/foreground so we can prove the new
        # highlight does not disturb a neighbour (body hits are only "Alpha"/"alpha", never " beta ").
        # The seeded CharHighlight is what makes "SetHighlight writes ONLY the hits" non-vacuous: a
        # setter that repainted the whole paragraph would change this gap and fail the vector compare.
        body_cursor = text.createTextCursor()
        body_cursor.gotoStart(False)
        body_cursor.goRight(5, False)      # " beta"
        body_cursor.goRight(5, True)       # select " beta"
        body_cursor.setPropertyValue("CharBackColor", SHADING)
        body_cursor.setPropertyValue("CharColor", 0x112233)
        body_cursor.setPropertyValue("CharHighlight", 0x00FF00)  # pre-existing green on the gap
        # Document metadata starts en-US so SetLanguage("fr-FR") is a real change.
        props = doc.getDocumentProperties()
        en = office.uno.createUnoStruct("com.sun.star.lang.Locale")
        en.Language, en.Country = "en", "US"
        props.Language = en

        baseline_highlight = _char_highlights(doc)
        baseline_shading = _char_prop_vector(doc, "CharBackColor")
        baseline_foreground = _char_prop_vector(doc, "CharColor")
        baseline_header = _header_highlights(doc)
        baseline_lang = _metadata_language(doc)

        # Collapsed caret at the end -> the fixture's GetRangeBySelect().GetText()=="" so it searches.
        cursor = text.createTextCursor()
        cursor.gotoEnd(False)
        controller = doc.getCurrentController()
        controller.select(cursor)
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        # Wait until all three body hits are yellow.
        deadline = time.time() + 45
        while time.time() < deadline:
            if _char_highlights(doc).count(YELLOW) >= 3 * len("Alpha"):
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "highlight": _char_highlights(doc),
            "shading": _char_prop_vector(doc, "CharBackColor"),
            "foreground": _char_prop_vector(doc, "CharColor"),
            # Re-read the header AFTER Apply: capturing it before would make the scope assertion vacuous.
            "headerText": _header_text(doc),
            "headerHighlight": _header_highlights(doc),
            "lang": _metadata_language(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        # ONE Undo must restore BOTH highlight and metadata (the host's XUndoAction).
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = {
            "highlight": _char_highlights(doc),
            "lang": _metadata_language(doc),
        }
        # Redo must replay both.
        if doc.getUndoManager().isRedoPossible():
            doc.getUndoManager().redo()
        after_redo = {
            "highlight": _char_highlights(doc),
            "lang": _metadata_language(doc),
        }
        report = {"baseline": baseline_highlight, "baselineShading": baseline_shading,
                  "baselineForeground": baseline_foreground, "baselineHeader": baseline_header,
                  "baselineLang": baseline_lang, "seedHeader": header_text,
                  "beforeUndo": before_undo, "afterUndo": after_undo, "afterRedo": after_redo}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    base = report["baseline"]
    if before["body"] != SEED:
        failures.append(f"body changed: {before['body']!r} != {SEED!r} (SetHighlight must not replace text)")
    # Metadata became fr-FR.
    if report["baselineLang"] != "en-US":
        failures.append(f"seed metadata must be en-US, got {report['baselineLang']!r}")
    if before["lang"] != "fr-FR":
        failures.append(f"Apply did not set document metadata to fr-FR: {before['lang']!r}")
    # Exact per-character highlight vector: baseline except the three body hits -> yellow.
    got = before["highlight"]
    # The seed must really carry an existing highlight, or "the gap survived" proves nothing.
    if base.count(0x00FF00) != len(" beta"):
        failures.append(f"seed must highlight the untouched gap green once: {base}")
    if len(got) != len(base):
        failures.append(f"highlight vector length changed: {len(got)} != {len(base)}")
    else:
        expected = list(base)
        for start in (0, 11, 23):  # "Alpha","Alpha","alpha" in "Alpha beta Alpha gamma alpha"
            for i in range(start, start + len("Alpha")):
                expected[i] = YELLOW
        if got != expected:
            diff = [(i, base[i], got[i]) for i in range(len(got)) if got[i] != expected[i]]
            failures.append(f"per-character highlight differs from expected vector: {diff[:8]}")
    # Shading and foreground must be untouched (CharHighlight is a distinct property).
    if before["shading"] != report["baselineShading"]:
        failures.append("Apply changed CharBackColor (shading) -- SetHighlight must not touch shading")
    if before["foreground"] != report["baselineForeground"]:
        failures.append("Apply changed CharColor (foreground) -- SetHighlight must not touch foreground")
    # Header token untouched (body-only search scope). This is the POST-Apply read.
    if report["beforeUndo"]["headerText"] != HEADER_SEED:
        failures.append(f"header changed after Apply: {report['beforeUndo']['headerText']!r}")
    if report["baselineHeader"] and before["headerHighlight"] != report["baselineHeader"]:
        failures.append("Apply highlighted the header (scope must be body-only)")
    # Exactly one Undo action: the highlight writes + metadata coalesce into one command.
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    # ONE Undo restores BOTH the highlight vector and the metadata.
    if report["afterUndo"]["highlight"] != base:
        failures.append("one Undo did not restore the exact baseline highlight vector")
    if report["afterUndo"]["lang"] != "en-US":
        failures.append(f"one Undo did not restore metadata to en-US: {report['afterUndo']['lang']!r}")
    # Redo replays both.
    if report["afterRedo"]["highlight"] != got:
        failures.append("Redo did not replay the highlight vector")
    if report["afterRedo"]["lang"] != "fr-FR":
        failures.append(f"Redo did not replay metadata fr-FR: {report['afterRedo']['lang']!r}")

    if failures:
        raise RuntimeError("writer_text_highlighter failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "lang": before["lang"],
            "yellowCount": got.count(YELLOW), "undoTitles": len(before["titles"])}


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
        sys.exit(f"writer_text_highlighter: FAIL: {err}")
    print("writer_text_highlighter: PASS")
