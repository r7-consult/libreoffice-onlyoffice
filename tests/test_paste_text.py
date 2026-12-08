"""Gate: executeMethod("PasteText") on a Calc session.

Upstream Quick Translator (config EditorsSupport includes "cell") and Thesaurus call
executeMethod("PasteText", [text]) unconditionally on a physical Insert click. The host
routed PasteText only to a Writer view cursor, so Calc threw "active document is not a
text document" and the insert silently did nothing.

The paste must:
  * write a literal block whose top-left is the selection's top-left,
  * split rows on newline and columns on tab,
  * leave a leading '=' as text, not a formula,
  * be exactly one Undo action.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "paste-text"
ROW1 = ["=SUM(1,2)", "col2", "col3"]
ROW2 = ["row2a", "row2b", "row2c"]

# The UNO python binding renders CellContentType as
# "<Enum instance com.sun.star.table.CellContentType ('TEXT')>". A literal string that starts
# with '=' must be TEXT, not FORMULA.
TEXT = "CellContentType ('TEXT')"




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
        # Destination is B2 (the selection's top-left); seed cells the paste will overwrite.
        selection = sheet.getCellRangeByName("B2")
        selection.setDataArray([["old-B2"]])
        sheet.getCellRangeByName("C2").setDataArray([["old-C2"]])
        assert controller.select(selection), "could not select B2"
        undo = doc.getUndoManager()
        undo.clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        _open_deck_and_wait(office, frame, mark)

        report = {
            "A10": harness.wait_cell(doc, "A10", "result="),
            "B2": harness.cell_string(doc, 0, "B2"),
            "C2": harness.cell_string(doc, 0, "C2"),
            "D2": harness.cell_string(doc, 0, "D2"),
            "B3": harness.cell_string(doc, 0, "B3"),
            "C3": harness.cell_string(doc, 0, "C3"),
            "D3": harness.cell_string(doc, 0, "D3"),
            # A leading '=' must be stored as literal text, not a formula.
            "B2_type": str(sheet.getCellRangeByName("B2").getType()),
            "undo_titles": list(undo.getAllUndoActionTitles()),
        }
        # The paste and the fixture's report SetValue are separate commands, so the paste is the
        # first action. Undo everything the plugin did, then prove the seeded cells came back.
        while undo.isUndoPossible():
            undo.undo()
        report["after_undo"] = [harness.cell_string(doc, 0, a) for a in ("B2", "C2", "D2", "B3", "C3", "D3")]
    finally:
        _close(doc)

    expected_after_undo = ["old-B2", "old-C2", "", "", "", ""]
    ok = (
        report.get("A10") == "result=true"
        and [report.get(k) for k in ("B2", "C2", "D2")] == ROW1
        and [report.get(k) for k in ("B3", "C3", "D3")] == ROW2
        and TEXT in (report.get("B2_type") or "")
        # Exactly two undo actions: the single paste plus the fixture's single report callCommand.
        # Two total therefore proves the paste is one undo step, not several.
        and len(report.get("undo_titles") or []) == 2
        and report.get("after_undo") == expected_after_undo
    )
    if not ok:
        raise RuntimeError(f"Calc PasteText failed: {json.dumps(report, indent=2)}")
    return report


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
        sys.exit(f"paste_text: FAIL: {err}")
    print("paste_text: PASS")
