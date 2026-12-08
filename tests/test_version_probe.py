"""Gate: GetVersion, GetSelectionType, and Api.ReplaceTextSmart in Writer.

The upstream Typograf and the six translator plugins branch on these:

    GetVersion -> undefined ? PasteText : (GetSelectionType -> "text" ? ReplaceTextSmart : PasteText)

So the host must answer GetVersion with a string (otherwise those plugins keep
using the PasteText fallback), answer GetSelectionType with "text" for a real
text/cell selection, and *actually support* Api.ReplaceTextSmart in Writer —
returning a version makes Writer plugins take the ReplaceTextSmart path.

The fixture reports the two method answers through observable document state:
  Calc:   C1 = "version=... sel=text", D1 = "applied=true", B3/C3 = SMART-1/SMART-2
  Writer: the live selection is replaced by "version=... sel=text"

Both run in one office so a single build proves both editor paths.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "version-probe"
CALC_SEED = "seed-A1"
WRITER_TEXT = "typography sample"



def _open_deck_and_wait(office, frame, mark):
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    hits = harness.wait_for_new_log(mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
    assert hits, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"
    commands = harness.wait_for_new_log(
        mark,
        lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ),
        timeout=30,
    )
    assert commands and commands[0].split("|")[1:4] == ["command", "ok", PLUGIN], (
        f"Fixture command failed: {commands!r}; recent {harness.read_log_lines()[mark:][-10:]!r}")


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        controller = doc.getCurrentController()
        sheet.getCellRangeByName("A1").setString(CALC_SEED)
        selection = sheet.getCellRangeByName("B3:C3")
        selection.setDataArray([["orig-1", "orig-2"]])
        assert controller.select(selection), "could not select B3:C3"
        undo = doc.getUndoManager()
        undo.clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        _open_deck_and_wait(office, frame, mark)
        report = {
            "A1": harness.cell_string(doc, 0, "A1"),
            "C1": harness.wait_cell(doc, "C1", "version="),
            "D1": harness.wait_cell(doc, "D1", "applied="),
            "B3": harness.cell_string(doc, 0, "B3"),
            "C3": harness.cell_string(doc, 0, "C3"),
            "undo_titles": list(undo.getAllUndoActionTitles()),
        }
        undo.undo()
        report["after_undo"] = [harness.cell_string(doc, 0, a) for a in ("A1", "C1", "D1", "B3", "C3")]
    finally:
        _close(doc)
    expected_report = "version=1.0.0 sel=text"
    ok = (
        report.get("C1") == expected_report
        and report.get("D1") == "applied=true"
        and report.get("B3") == "SMART-1"
        and report.get("C3") == "SMART-2"
        and report.get("A1") == CALC_SEED
        and report.get("after_undo") == [CALC_SEED, "", "", "orig-1", "orig-2"]
    )
    if not ok:
        raise RuntimeError(f"Calc path failed: {json.dumps(report, indent=2)}")
    return report["C1"]


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        doc.getText().setString(WRITER_TEXT)
        cursor = doc.getText().createTextCursor()
        cursor.gotoStart(False)
        cursor.gotoEnd(True)
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select the paragraph")
        undo = doc.getUndoManager()
        undo.clear()
        mark = harness.log_mark()
        _open_deck_and_wait(office, frame, mark)
        deadline = time.time() + 30
        text = ""
        while time.time() < deadline:
            text = doc.getText().getString()
            if text.startswith("version="):
                break
            time.sleep(0.5)
        titles = list(undo.getAllUndoActionTitles())
    finally:
        _close(doc)
    expected = "version=1.0.0 sel=text"
    if text != expected:
        raise RuntimeError(f"Writer ReplaceTextSmart failed: {text!r}, expected {expected!r}")
    if len(titles) != 1:
        raise RuntimeError(f"Writer ReplaceTextSmart must be one Undo action, got {titles!r}")
    return text


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office), "writer": _writer_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"version_probe: FAIL: {err}")
    print("version_probe: PASS")
