"""Stage 5 gate (draft): callCommand, watchdog, one-step Undo.

Pass:
  - the 100x100 write completes in <= 1000 ms as reported by the page (criterion 3);
  - a timed-out command first reads back its 2x2 bulk write, then the next
    command reads the restored selection;
  - one Undo leaves A1 empty and restores the original formula, text, and number
    in B1:D1 (criterion 3, Undo part);
  - the infinite loop ends with TimeoutError and LibreOffice still answers UNO (criterion 4).
Numbers go to the log; docs/RESULTS.md records them.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def cell_content(cell):
    kind = cell.getType().value
    if kind == "FORMULA":
        return kind, cell.getFormula(), cell.getValue()
    if kind == "VALUE":
        return kind, cell.getValue()
    return kind, cell.getString()


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    results = {}
    try:
        doc = office.new_document("calc")
        sheet = doc.getSheets().getByIndex(0)
        cells = {address: sheet.getCellRangeByName(address) for address in ("B1", "C1", "D1")}
        cells["B1"].setFormula("=2+3")
        cells["C1"].setString("=literal")
        cells["D1"].setValue(47)
        expected_selection = [[103.0, "top right"], ["bottom left", 204.0]]
        selected_range = sheet.getCellRangeByName("Z103:AA104")
        selected_range.setDataArray(tuple(tuple(row) for row in expected_selection))
        controller = doc.getCurrentController()
        if not controller.select(selected_range):
            raise RuntimeError("Calc did not select Z103:AA104")
        frame = controller.getFrame()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        fill = harness.wait_for_new_log(mark, lambda l: "|plugin-test|cmd_fill|" in l, timeout=60)
        timeout = harness.wait_for_new_log(mark, lambda l: "|plugin-test|cmd_timeout|" in l, timeout=60)
        selection_result = "|plugin-test|cmd_selection|"
        selection_error = "|plugin-test|cmd_selection_error|"
        selection = harness.wait_for_new_log(
            mark, lambda line: selection_result in line or selection_error in line, timeout=60)
        if selection and selection_result in selection[-1]:
            results["selection_values"] = json.loads(selection[-1].split(selection_result, 1)[1])
        elif selection:
            results["selection_error"] = json.loads(selection[-1].split(selection_error, 1)[1])
        results["selection_matches"] = results.get("selection_values") == expected_selection
        rejected = harness.wait_for_new_log(mark, lambda line: "|plugin-test|cmd_rollback|" in line, timeout=30)
        results["iteration_rollback"] = bool(rejected and "range iteration callback failed" in rejected[-1]
                                             and list(map(list, selected_range.getDataArray())) == expected_selection
                                             and not doc.getUndoManager().isRedoPossible())

        ms = None
        if fill:
            m = re.search(r'"ms":\s*(\d+)', fill[-1])
            ms = int(m.group(1)) if m else None
        results["fill_ms"] = ms
        results["fill_within_1s"] = ms is not None and ms <= 1000
        results["timeout_reported"] = bool(timeout) and "TimeoutError" in timeout[-1]
        results["timeout_bulk_rollback"] = results["timeout_reported"] and results["selection_matches"]

        a1_before = harness.cell_string(doc, 0, "A1")
        after_fill = {address: cell_content(cell) for address, cell in cells.items()}
        harness.dispatch(office, frame, ".uno:Undo")
        time.sleep(1)
        a1_after = harness.cell_string(doc, 0, "A1")
        after_undo = {address: cell_content(cell) for address, cell in cells.items()}
        results["a1_before_undo"] = a1_before
        results["a1_after_undo"] = a1_after
        results["undo_clears_fill"] = a1_before == "0" and a1_after == ""
        results["b1_d1_after_fill"] = after_fill
        results["b1_d1_after_undo"] = after_undo
        results["fill_writes_numbers"] = after_fill == {
            "B1": ("VALUE", 1), "C1": ("VALUE", 2), "D1": ("VALUE", 3),
        }
        results["undo_restores_typed_content"] = after_undo == {
            "B1": ("FORMULA", "=2+3", 5), "C1": ("TEXT", "=literal"), "D1": ("VALUE", 47),
        }

        # Criterion 4: LibreOffice still answers UNO after the watchdog fired.
        results["uno_alive_after_timeout"] = doc.getSheets().getCount() >= 1
        doc.close(True)
    finally:
        office.stop()

    print(json.dumps(results, indent=2))
    return all([results["fill_within_1s"], results["timeout_bulk_rollback"], results["undo_clears_fill"],
                results["fill_writes_numbers"], results["undo_restores_typed_content"],
                results["uno_alive_after_timeout"], results["iteration_rollback"]])


if __name__ == "__main__":
    result = run()
    print("stage5:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
