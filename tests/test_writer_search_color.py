"""Gate: ApiDocument.Search(sText, isMatchCase) returns live hit ranges; SetColor colours every hit.

Upstream `example_search_and_change_text_background_color` (Format>Color all) does
`oDocument.Search(text, false)` then `arrRanges[i].SetColor(r,g,b,false)` for each hit
(scripts/code.js:57-70). The host had no ApiDocument.Search, so the click threw. This gate proves the
MAPPED-LIMITED subset: a literal, case-optional body search returning one range per hit in document
order, each formattable in place via the same character-property owner as ApiTextRange.SetColor.

The gate seeds "Alpha beta Alpha gamma alpha" in the body AND "Alpha in header" in the page header. The
plugin first proves the search contract (case-sensitive vs not, literal non-regex, no-match [] and document
order) and that a saved range is not redirected by a later search, then colours every hit. Through UNO it
asserts: the body text is unchanged; the FULL per-character colour vector equals the baseline everywhere
except exactly the three body hits (0xEE3322); the header token is NOT coloured (body-only scope); and one
Undo restores the exact baseline colour vector. An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-search-color"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
SEED = "Alpha beta Alpha gamma alpha"
HEADER_SEED = "Alpha in header"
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


def _char_colors(doc):
    """The full per-character colour vector of the body, in document order."""
    colors = []
    paragraphs = doc.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                text = portion.getString()
                color = int(portion.getPropertyValue("CharColor"))
            except Exception:  # noqa: BLE001 - non-text portions (images, etc.)
                continue
            colors.extend([color] * len(text))
    return colors


def _header_colors(doc):
    """The full per-character colour vector of the default page header, or None if absent."""
    try:
        page = doc.getStyleFamilies().getByName("PageStyles").getByName("Standard")
        if not page.getPropertyValue("HeaderIsOn"):
            return None
        header = page.getPropertyValue("HeaderText")
    except Exception:  # noqa: BLE001 - no header style available
        return None
    colors = []
    paragraphs = header.createEnumeration()
    while paragraphs.hasMoreElements():
        portion_enum = paragraphs.nextElement().createEnumeration()
        while portion_enum.hasMoreElements():
            portion = portion_enum.nextElement()
            try:
                text = portion.getString()
                color = int(portion.getPropertyValue("CharColor"))
            except Exception:  # noqa: BLE001
                continue
            colors.extend([color] * len(text))
    return colors


def _seed_header(doc):
    """Turn on the Standard page header and insert HEADER_SEED there. Returns its text."""
    page = doc.getStyleFamilies().getByName("PageStyles").getByName("Standard")
    page.setPropertyValue("HeaderIsOn", True)
    header = page.getPropertyValue("HeaderText")
    cursor = header.createTextCursor()
    header.insertString(cursor, HEADER_SEED, False)
    return header.getString()


def _red_texts(portions):
    return [t for t, c in portions if c == RED]


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        text = doc.getText()
        text.setString(SEED)
        header_text = _seed_header(doc)
        baseline_colors = _char_colors(doc)
        baseline_header_colors = _header_colors(doc)
        # Put the caret at the end so the search runs over the whole body regardless of the caret.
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

        deadline = time.time() + 45
        while time.time() < deadline:
            if len(_red_texts(_portions(doc))) >= 3:
                break
            time.sleep(0.25)

        before_undo = {
            "body": text.getString(),
            "portions": _portions(doc),
            "colors": _char_colors(doc),
            "headerColors": _header_colors(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if before_undo["titles"]:
            doc.getUndoManager().undo()
        after_undo = {
            "body": text.getString(),
            "portions": _portions(doc),
            "colors": _char_colors(doc),
        }
        report = {"baseline": baseline_colors, "baselineHeader": baseline_header_colors,
                  "headerText": header_text,
                  "beforeUndo": before_undo, "afterUndo": after_undo}
    finally:
        _close(doc)

    failures = []
    before = report["beforeUndo"]
    if before["body"] != SEED:
        failures.append(f"body changed: {before['body']!r} != {SEED!r} (SetColor must not replace text)")
    red = _red_texts(before["portions"])
    # Case-insensitive search over the seed matches "Alpha","Alpha","alpha": all three must be red.
    if sorted(red) != ["Alpha", "Alpha", "alpha"]:
        failures.append(f"coloured hits {red!r} != ['Alpha','Alpha','alpha']")
    # The two literal gaps must not be coloured.
    for gap in (" beta ", " gamma "):
        for value, color in before["portions"]:
            if value == gap and color == RED:
                failures.append(f"neighbour {gap!r} was coloured too (Search must only touch its hits)")
    kept = _red_texts(report["afterUndo"]["portions"])
    if kept:
        failures.append(f"one Undo did not restore colour: {kept!r}")
    if report["afterUndo"]["body"] != SEED:
        failures.append(f"Undo changed the text: {report['afterUndo']['body']!r}")
    # Full per-character colour vector: identical to the baseline EXCEPT the exact body hit positions.
    base = report["baseline"]
    got = before["colors"]
    if len(got) != len(base):
        failures.append(f"colour vector length changed: {len(got)} != {len(base)}")
    else:
        hit_spans = [(m, m + len("Alpha")) for m in (0, 11)]
        hit_spans.append((23, 23 + len("alpha")))  # case-insensitive hit on "alpha"
        expected_colors = list(base)
        for start, end in hit_spans:
            for i in range(start, end):
                expected_colors[i] = RED
        if got != expected_colors:
            diff = [(i, base[i], got[i]) for i in range(len(got)) if got[i] != expected_colors[i]]
            failures.append(f"per-character colours differ from the exact expected vector: {diff[:8]}")
    # Undo must restore the EXACT baseline colour vector, not merely "not red".
    if report["afterUndo"]["colors"] != base:
        failures.append("one Undo did not restore the exact baseline colour vector")
    # The header token must stay UNCOLOURED: the search scope is the body, not the whole document.
    if report["headerText"] != HEADER_SEED:
        failures.append(f"header seed changed: {report['headerText']!r}")
    if report["baselineHeader"] and before["headerColors"] != report["baselineHeader"]:
        failures.append("search coloured the header (scope must be body-only)")
    if len(before["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {before['titles']!r}")
    if not before["titles"]:
        failures.append("no edit was applied (Search->SetColor did not reach the document)")
    if failures:
        raise RuntimeError("writer_search_color failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"body": before["body"], "red": sorted(red),
            "header": report["headerText"], "undoTitles": len(before["titles"])}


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
        sys.exit(f"writer_search_color: FAIL: {err}")
    print("writer_search_color: PASS")
