"""Api.ReplaceTextSmart on a real Calc selection, in one Undo context.

``Api.ReplaceTextSmart(lines, tab, newLine)`` is the shared seam behind ~9 upstream ONLYOFFICE
text plugins (Chinese Formatter "Smart Convert", Serbian Text Converter, Translator, LanguageTool,
...). The host implements it as a JS shim over the existing ``calc.selection`` / ``calc.getRange`` /
``calc.setRange`` ops: it reads the selected rectangle row-major, writes one supplied string per
cell, and leaves any omitted cells untouched.

The fixture (tests/plugins/replace-text-smart) runs one callCommand on that live selection:
  B3/B4 = the two replacements ("SMART-1"/"SMART-2")
  A1    = "applied=true"   (the call returned true and did not throw)
  C1/C2 = the replacements read back from B3/B4
  D1    = "selected"       (GetSelection() resolved on a real selection)

Pass requires B3==SMART-1, B4==SMART-2, C1==SMART-1, C2==SMART-2, D1==selected, and exactly one
undo action that restores the seeded originals (and clears the report cells) when undone. That is
observable document state, so it runs on a release build (no PH_TEST_HOOKS).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "replace-text-smart"
SEED = ("orig-1", "orig-2")




def run():
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for command assertions"
    results = {}
    doc = None
    with harness.checked_office(timeout=30) as office:
        try:
            doc = office.new_document("calc")
            sheet = harness.sheet(doc)
            controller = doc.getCurrentController()
            selection = sheet.getCellRangeByName("B3:B4")
            selection.setDataArray([[SEED[0]], [SEED[1]]])
            assert controller.select(selection), "could not select B3:B4"
            assert controller.getSelection().getRangeAddress() == selection.getRangeAddress()

            undo = doc.getUndoManager()
            undo.clear()
            frame = controller.getFrame()
            frame.activate()
            mark = harness.log_mark()
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            handshakes = harness.wait_for_new_log(
                mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
            if not handshakes:
                raise RuntimeError(f"no {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}")

            if harness.wait_cell(doc, "A1", "applied=true", exact=True) is None:
                raise RuntimeError(
                    f"command did not report success: "
                    f"A1={harness.cell_string(doc, 0, 'A1')!r} C1={harness.cell_string(doc, 0, 'C1')!r}")

            results["B3"] = harness.cell_string(doc, 0, "B3")
            results["B4"] = harness.cell_string(doc, 0, "B4")
            results["C1"] = harness.cell_string(doc, 0, "C1")
            results["C2"] = harness.cell_string(doc, 0, "C2")
            results["D1"] = harness.cell_string(doc, 0, "D1")
            results["undo_titles"] = list(undo.getAllUndoActionTitles())

            undo.undo()
            results["after_undo"] = [harness.cell_string(doc, 0, a) for a in ("B3", "B4", "A1", "C1", "C2", "D1")]
            results["undo_after"] = undo.isUndoPossible()
        finally:
            if doc is not None:
                try:
                    doc.setModified(False)
                    doc.close(True)
                except Exception:  # noqa: BLE001 - best effort during teardown
                    pass

    print(json.dumps(results, indent=2))
    ok = (
        results.get("B3") == "SMART-1"
        and results.get("B4") == "SMART-2"
        and results.get("C1") == "SMART-1"
        and results.get("C2") == "SMART-2"
        and results.get("D1") == "selected"
        and len(results.get("undo_titles", [])) == 1
        and results.get("after_undo") == [SEED[0], SEED[1], "", "", "", ""]
        and results.get("undo_after") is False
    )
    return ok


if __name__ == "__main__":
    ok = run()
    print("replace-text-smart:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
