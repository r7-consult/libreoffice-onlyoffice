"""Gate: executeMethod("GetSelectedContent", [{type:"text"}]) returns the live selection.

The Chinese Formatter's Smart Convert calls this when GetSelectedText is empty, so an
unimplemented or erroring reply breaks that path. This gate proves the executeMethod seam
returns the selection via an observable document edit (no test hooks needed). Both editor
paths in one run, because Smart Convert needs both: Writer reports the paragraph text and
Calc's sheet selection only materialises as a transferable.

Calc: seed A1, select B3:C3, open the deck. The fixture reads the selection and reports
`content=<text>` into A1 and `got=<bool>` into B1 via callCommand.
Writer: type a known paragraph, select it, open the deck. The fixture replaces the selection
with `content=<text> got=<bool>` (writer.insertText replaces the live selection).

The gate reads the reports through UNO and checks the Calc Undo restores the original sheet.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

SEED = "seed-A1"
CALC_SELECTION = ("calc-sel-1", "calc-sel-2")
WRITER_TEXT = "Hello selected content 123"
HANDSHAKE = "|protocol|handshake|selected-content|"




def _open_deck_and_wait(office, frame, mark):
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    hits = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
    assert hits, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"
    cmd = harness.wait_for_new_log(
        mark,
        lambda line: line.split("|")[1:4] in (
            ["command", "ok", "selected-content"],
            ["command", "error", "selected-content"],
            ["command", "timeout", "selected-content"],
        ),
        timeout=30,
    )
    assert cmd and cmd[0].split("|")[1:4] == ["command", "ok", "selected-content"], \
        f"Fixture command failed: {cmd!r}; recent {harness.read_log_lines()[mark:][-10:]!r}"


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
        sheet.getCellRangeByName("A1").setString(SEED)
        selection = sheet.getCellRangeByName("B3:C3")
        selection.setDataArray([[CALC_SELECTION[0], CALC_SELECTION[1]]])
        assert controller.select(selection), "could not select B3:C3"
        undo = doc.getUndoManager()
        undo.clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        _open_deck_and_wait(office, frame, mark)

        report = {
            "A1": harness.wait_cell(doc, "A1", "content="),
            "B1": harness.wait_cell(doc, "B1", "got="),
            "B3": harness.cell_string(doc, 0, "B3"),
            "C3": harness.cell_string(doc, 0, "C3"),
            "undo_titles": list(undo.getAllUndoActionTitles()),
        }
        undo.undo()
        report["after_undo"] = [harness.cell_string(doc, 0, a) for a in ("A1", "B1", "B3", "C3")]
        report["undo_after"] = undo.isUndoPossible()
    finally:
        _close(doc)
    # The Calc transferable delivers one row per line, cells separated by a tab, and a
    # trailing newline after the last row.
    expected = "content=" + CALC_SELECTION[0] + "\t" + CALC_SELECTION[1] + "\n"
    ok = (
        report.get("A1") == expected
        and report.get("B1") == "got=true"
        and report.get("B3") == CALC_SELECTION[0]
        and report.get("C3") == CALC_SELECTION[1]
        and len(report.get("undo_titles", [])) == 1
        and report.get("after_undo") == [SEED, "", CALC_SELECTION[0], CALC_SELECTION[1]]
        and report.get("undo_after") is False
    )
    if not ok:
        raise RuntimeError(f"Calc path failed: {json.dumps(report, indent=2)}")
    return report.get("A1")


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        doc.getText().setString(WRITER_TEXT)
        # gotoEnd(False) collapses the cursor; selecting the paragraph needs both ends.
        cursor = doc.getText().createTextCursor()
        cursor.gotoStart(False)
        cursor.gotoEnd(True)
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select the paragraph")
        mark = harness.log_mark()
        _open_deck_and_wait(office, frame, mark)

        # InsertContent replaced the selection; the whole document is the report.
        deadline = time.time() + 30
        report = ""
        while time.time() < deadline:
            report = doc.getText().getString()
            if report.startswith("content="):
                break
            time.sleep(0.5)
    finally:
        _close(doc)
    expected = "content=" + WRITER_TEXT + " got=true"
    if report != expected:
        raise RuntimeError(f"Writer path failed: {report!r}, expected {expected!r}")
    return report


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == "selected-content", \
        f"Set PLUGINHOST_PLUGIN=selected-content"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {
            "calc": _calc_pass(office),
            "writer": _writer_pass(office),
        }
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"selected_content: FAIL: {err}")
    print("selected_content: PASS")
