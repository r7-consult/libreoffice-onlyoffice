"""Prove ApiDocument.InsertContent([para]) carries the detached paragraph's properties (MLR-55).

easybib's bibliography flow (easybib.js:205-242) builds a detached paragraph, calls
SetTabs([4320,7200],["center","right"]) and AddTabStop/AddLineBreak, then
``oDocument.InsertContent([oParagraph])`` with NO isInline. Before slice 42 the shim's InsertContent routed
only text segments to writer.insertRuns and dropped the paragraph properties, so the tab stops never
reached the document. This gate drives easybib's exact shape with a caret INSIDE paragraph 0 and asserts
through UNO that the resulting paragraph has the two real tab stops (ParaTabStops CENTER/RIGHT at the
measured 1/100 mm positions), a real TAB and soft break in its text, that ALPHA keeps one of its two
paragraphs (no blank paragraph left behind), one Undo, and one Undo restores the seed. An API reply is
never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "insert-content-props"
MARKER = "PASSED"
ALPHA = "ALPHA"
BRAVO = "BRAVO"
INSERTED = "\tBibliography\nentry"
STOPS_TWIPS = (4320, 7200)
STOPS_ALIGN = ("CENTER", "RIGHT")
TWIP_TO_CENTIMM = 2540.0 / 1440.0


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001
            pass


def _paras(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001
            continue
    return out


def _seed(doc):
    text = doc.getText()
    cursor = text.createTextCursor()
    text.insertString(cursor, ALPHA, False)
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
    text.insertString(cursor, BRAVO, False)


def _tab_stops(paragraph):
    value = paragraph.getPropertyValue("ParaTabStops")
    out = []
    for stop in value:
        align = getattr(stop.Alignment, "value", str(stop.Alignment))
        out.append((int(stop.Position), align))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        paras = _paras(doc)
        assert len(paras) == 2, f"seed produced {len(paras)} paragraphs, expected 2"
        assert [p.getString() for p in paras] == [ALPHA, BRAVO], \
            f"seed text = {[p.getString() for p in paras]!r}"

        # Put a COLLAPSED caret inside paragraph 0 (at its end), easybib's real flow: the plugin runs at the
        # caret. This also proves the insert merges into the current paragraph and leaves no blank paragraph.
        controller = doc.getCurrentController()
        body_cursor = doc.getText().createTextCursor()
        body_cursor.gotoStart(False)
        body_cursor.goRight(len(ALPHA), False)  # collapsed caret after "ALPHA"
        assert controller.select(body_cursor), "Writer did not accept the caret"
        undo = doc.getUndoManager()
        undo.clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            current = _paras(doc)
            texts = [p.getString() for p in current]
            if texts and BRAVO + MARKER in texts and any(t.startswith("\tBibliography") for t in texts):
                break
            time.sleep(0.25)

        live = _paras(doc)
        texts = [p.getString() for p in live]
        assert len(live) == 2, (
            f"InsertContent must not add or drop paragraphs; got {texts!r} "
            f"(a stray empty paragraph means a blank block was created)")
        index = 0
        assert texts[1] == BRAVO + MARKER, f"BRAVO marker missing: {texts!r}"

        paragraph_text = texts[index]
        assert paragraph_text == ALPHA + INSERTED, \
            f"caret paragraph is {paragraph_text!r}, expected {ALPHA + INSERTED!r}"
        assert "\t" in paragraph_text, f"inserted paragraph has no real TAB: {paragraph_text!r}"
        assert paragraph_text.count("\n") == 1, f"expected one soft break: {paragraph_text!r}"

        stops = _tab_stops(live[index])
        assert len(stops) == 2, f"ParaTabStops has {len(stops)} stops, expected 2: {stops!r}"
        expected_positions = [round(twips * TWIP_TO_CENTIMM) for twips in STOPS_TWIPS]
        actual_positions = [pos for pos, _ in stops]
        assert actual_positions == expected_positions, (
            f"ParaTabStops Position = {actual_positions}, expected (measured twips->1/100mm) "
            f"{expected_positions}")
        actual_align = [align for _, align in stops]
        assert actual_align == list(STOPS_ALIGN), \
            f"ParaTabStops Alignment = {actual_align}, expected {list(STOPS_ALIGN)}"

        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"expected exactly one Undo action, got {titles!r}"
        assert titles[0].startswith("Plugin command #"), f"Undo title {titles[0]!r}"

        undo.undo()
        restored = [p.getString() for p in _paras(doc)]
        assert restored == [ALPHA, BRAVO], f"one Undo restored {restored!r}, expected ['ALPHA','BRAVO']"
        errors = [line for line in harness.read_log_lines()[mark:] if "command|error" in line]
        assert not errors, f"Unexpected command error: {errors!r}"
        return {
            "seed": [ALPHA, BRAVO],
            "after": texts,
            "insertedString": paragraph_text,
            "insertedIndex": index,
            "tabStops": {"positions": actual_positions, "alignments": actual_align,
                         "expectedPositions": expected_positions,
                         "unit": "1/100 mm (centi-mm); round(twips*2540/1440)"},
            "undoTitles": titles,
            "restored": restored,
        }
    finally:
        _close(doc)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=60) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2, default=str))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"insert_content_props: FAIL: {err}")
    print("insert_content_props: PASS")
