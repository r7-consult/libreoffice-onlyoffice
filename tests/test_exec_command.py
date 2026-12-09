"""Gate: Asc.plugin.executeCommand("command", script) runs a raw Document Builder script (MLR-56).

Upstream plugin_base_api.js:402-421 defines "command" as: execute the script and leave the window
open. easybib (scripts/easybib.js:243) and pixabay (scripts/pixabay.js:268) build the script as a
string and pass it to executeCommand. Before this slice the host's runtime only handled "close", so
the script was silently dropped and the bibliography edit never reached LibreOffice.

The fixture first checks the seed through callCommand, then sends easybib's exact raw script through
executeCommand. The Python gate reads the result through UNO: the caret paragraph text, the real tab
stops, BRAVO's PASSED marker, exactly one Plugin command Undo, and one Undo restoring the seed.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "exec-command"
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
    out = []
    for stop in paragraph.getPropertyValue("ParaTabStops"):
        align = getattr(stop.Alignment, "value", str(stop.Alignment))
        out.append((int(stop.Position), align))
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        _seed(doc)
        assert [p.getString() for p in _paras(doc)] == [ALPHA, BRAVO], "seed paragraphs"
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
            texts = [p.getString() for p in _paras(doc)]
            if len(texts) == 2 and texts[0] == ALPHA + INSERTED and texts[1] == BRAVO + MARKER:
                break
            time.sleep(0.25)
        else:
            texts = [p.getString() for p in _paras(doc)]
            raise AssertionError(f"executeCommand script did not land: {texts!r}")

        live = _paras(doc)
        texts = [p.getString() for p in live]
        paragraph_text = texts[0]
        assert paragraph_text == ALPHA + INSERTED, \
            f"caret paragraph is {paragraph_text!r}, expected {ALPHA + INSERTED!r}"
        assert "\t" in paragraph_text, f"inserted paragraph has no real TAB: {paragraph_text!r}"
        assert paragraph_text.count("\n") == 1, f"expected one soft break: {paragraph_text!r}"

        stops = _tab_stops(live[0])
        expected_positions = [round(twips * TWIP_TO_CENTIMM) for twips in STOPS_TWIPS]
        actual_positions = [pos for pos, _ in stops]
        actual_align = [align for _, align in stops]
        assert actual_positions == expected_positions, \
            f"ParaTabStops Position = {actual_positions}, expected {expected_positions}"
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
            "tabStops": {"positions": actual_positions, "alignments": actual_align,
                         "expectedPositions": expected_positions},
            "undoTitles": titles,
            "restored": restored,
        }
    finally:
        _close(doc)


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        result = _writer_pass(office)
    print(json.dumps({"writer": result}, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"exec_command: FAIL: {err}")
    print("exec_command: PASS")
