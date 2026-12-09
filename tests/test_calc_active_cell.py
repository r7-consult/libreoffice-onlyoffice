"""Gate: GetActiveCell reads C3 both alone and as the rightmost cell in B3:C3.

The fixture checks the range type, C3 value and argument refusal inside callCommand.
UNO verifies the selection, the marker written to A1 and its removal with one Undo.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-active-cell"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
SEED = "seed-c3-value"
NEIGHBOR = "neighbor-b3-value"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _check_selection(office, doc, selection):
    sheet = harness.sheet(doc)
    controller = doc.getCurrentController()
    frame = controller.getFrame()
    assert controller.select(sheet.getCellRangeByName("C3")), "could not select C3"
    if selection == "B3:C3":
        # Shift+Left extends the selection but leaves its cursor at the starting cell.
        harness.dispatch(office, frame, ".uno:GoLeftSel")
    expected = sheet.getCellRangeByName(selection).AbsoluteName
    actual = controller.getSelection().AbsoluteName
    assert actual == expected, (actual, expected)
    # Test-only diagnostic for the 25.2/25.8 prebuilts: after three header fields,
    # the first sheet's view record starts with zero-based cursor column/row.
    view_data = controller.getViewData()
    fields = view_data.split(";") if isinstance(view_data, str) else []
    assert len(fields) >= 4 and fields[3].startswith("2/2/"), (selection, "expected C3 cursor", view_data)

    undo = doc.getUndoManager()
    undo.clear()
    assert harness.cell_string(doc, 0, "A1") == "", selection
    mark = harness.log_mark()
    harness.dispatch(office, frame, f"vnd.pluginhost:{PLUGIN}:check-active-cell")
    outcomes = (["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN])
    replies = harness.wait_for_new_log(mark, lambda line: line.split("|")[1:4] in outcomes, timeout=45)
    assert replies and replies[0].split("|")[2] == "ok", (selection, harness.read_log_lines()[mark:][-8:])
    marker = harness.cell_string(doc, 0, "A1")
    assert marker == MARKER, (selection, marker)
    titles = list(undo.getAllUndoActionTitles())
    assert len(titles) == 1, (selection, titles)
    undo.undo()
    assert harness.cell_string(doc, 0, "A1") == "" and not undo.isUndoPossible(), selection
    assert harness.cell_string(doc, 0, "C3") == SEED, selection
    assert harness.cell_string(doc, 0, "B3") == NEIGHBOR, selection
    return {"A1": marker, "undo_titles": titles}


def _calc_pass(office):
    mark = harness.log_mark()
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        sheet.getCellRangeByName("B3").setString(NEIGHBOR)
        sheet.getCellRangeByName("C3").setString(SEED)
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        registered = f"|protocol|contextMenu|{PLUGIN}|items=1"
        assert harness.wait_for_new_log(mark, lambda line: registered in line, timeout=30), "fixture not ready"
        return {selection: _check_selection(office, doc, selection) for selection in ("C3", "B3:C3")}
    finally:
        _close(doc)


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"calc_active_cell: FAIL: {err}")
    print("calc_active_cell: PASS")
