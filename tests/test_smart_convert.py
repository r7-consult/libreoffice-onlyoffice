"""End-to-end Calc gate for the pinned Chinese Formatter's Smart Convert flow.

This is the first test that drives the whole two-window child-event seam:

  Smart Convert -> spacing-options dialog (Confirm, button 0)
    -> report window (isModal:false, Apply & Save / Cancel)
      -> child page fires onWindowReportReady -> parent winReport.command("onReportPageData")
        -> child page fires onReportWindowClosed -> parent onWindowReportMessage
          -> batchReplaceResultHandler -> Api.ReplaceTextSmart -> one native Calc write, one Undo.

Loading a window or receiving a reply is not proof: the assertions are the observable cell
contents, the preservation of untouched cells, and exactly one Undo that restores the originals.
"""

from contextlib import suppress
import os
from pathlib import Path
import subprocess
import sys
import time

PLUGIN = "chineseautoformattool"
SMART_CONVERT = "Smart Convert"

# Upstream runFormatCheck normalizes Chinese-context punctuation. Tab-separated cells become
# separate lines only when editorType=="cell"; without it the report collapses B3:C3 into one
# line and writes a tab-joined string into B3 -- the exact bug this gate pins.
ORIGINAL = ("你好,世界!", "中文?")
CONVERTED = ("你好，世界！", "中文？")


def click_native_button(name, *, expect_dialog=True, timeout=30):
    """Click a native GTK dialog button (the PluginWindow buttons) by accessible name."""
    import pyatspi as at
    from gi.repository import GLib

    def find():
        state = {"dialogs": 0, "button": None}

        def walk(node, depth=0):
            try:
                role = node.getRoleName()
                node_state = node.getState()
                visible = (node_state.contains(at.STATE_VISIBLE)
                           and node_state.contains(at.STATE_SHOWING))
                if role in ("dialog", "frame") and visible:
                    state["dialogs"] += 1
                if (role == "push button" and node.name == name and visible
                        and node_state.contains(at.STATE_SENSITIVE)):
                    state["button"] = node
                    return
                if depth < 14 and state["button"] is None:
                    for index in range(min(node.childCount, 80)):
                        walk(node[index], depth + 1)
                        if state["button"] is not None:
                            return
            except (GLib.Error, IndexError, NotImplementedError):
                pass

        walk(at.Registry.getDesktop(0))
        return state

    deadline = time.monotonic() + timeout
    saw_dialog = False
    while time.monotonic() < deadline:
        state = find()
        saw_dialog = saw_dialog or bool(state["dialogs"])
        button = state["button"]
        if button is not None:
            x, y, width, height = button.queryComponent().getExtents(at.DESKTOP_COORDS)
            if min(x, y) >= 0 and min(width, height) > 0:
                subprocess.run(["xdotool", "mousemove", str(x + width // 2),
                                str(y + height // 2), "click", "1"], check=True, timeout=5)
                return "CLICKED"
        time.sleep(0.15)
    if expect_dialog and saw_dialog:
        raise RuntimeError(f"A native dialog was visible but {name!r} was not clickable")
    return "NOT FOUND"


def exercise(harness, office, report_python):
    from test_stage15 import system_command
    from test_upstream_datepicker import open_calc_via_ipc, snapshot

    doc = open_calc_via_ipc(harness, office)
    controller = doc.getCurrentController()
    sheet = controller.getActiveSheet()
    selection = sheet.getCellRangeByName("B3:C3")
    b3, c3, d3 = (sheet.getCellRangeByName(address) for address in ("B3", "C3", "D3"))

    selection.setDataArray((ORIGINAL,))
    d3.setFormula("=13+29")
    before = tuple(snapshot(cell) for cell in (b3, c3, d3))
    assert selection.getDataArray() == (ORIGINAL,), before
    assert d3.getValue() == 42, before
    assert controller.select(selection), "Could not select B3:C3"
    assert controller.getSelection().getRangeAddress() == selection.getRangeAddress()

    undo = doc.getUndoManager()
    undo.clear()
    mark = harness.log_mark()
    harness.show_sidebar_deck(office, controller.getFrame())
    handshakes = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=15,
    )
    assert handshakes, f"No fresh {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}"
    assert not undo.isUndoPossible(), undo.getAllUndoActionTitles()

    def click(name, timeout):
        return system_command(report_python, "-I", str(Path(__file__).resolve()),
                              "--dialog-click", name, timeout=timeout)

    # 1) Smart Convert opens the spacing-options dialog; Confirm (button 0) runs proceedToReport().
    #    The toolbar lives in the WebKit page, so the click runs in the AT-SPI system python.
    mark = harness.log_mark()
    system_command(report_python, "-I",
                   str(Path(__file__).resolve().parent / "test_upstream_chinese_formatter.py"),
                   "--physical-click", SMART_CONVERT, timeout=30)
    assert click("Confirm", 30) == "CLICKED", "Spacing options dialog did not expose Confirm"
    # The report window is created only after plugin.button(0) runs proceedToReport(), so the two
    # modal loads are sequential, not simultaneous. wait_for_new_log returns on the FIRST match, so
    # poll until a second modal page has finished loading before reading it as "both dialogs".
    deadline = time.monotonic() + 25
    report_loaded = []
    while time.monotonic() < deadline:
        report_loaded = [line for line in harness.read_log_lines()[mark:]
                         if "|webhost|modal-load-finished" in line]
        if len(report_loaded) >= 2:
            break
        time.sleep(0.25)
    assert len(report_loaded) >= 2, (
        f"Expected both dialogs to load, got {report_loaded!r}; "
        f"recent log: {harness.read_log_lines()[mark:][-12:]!r}"
    )

    # 2) The report page receives onReportPageData and exposes Apply & Save. Clicking it fires
    #    onReportWindowClosed -> onWindowReportMessage -> ReplaceTextSmart.
    #    Re-anchor the mark: the sheet fallback already emitted one `command|ok` before the report
    #    opened, so only lines after both dialogs have loaded prove the ReplaceTextSmart write.
    mark = harness.log_mark()
    assert click("Apply & Save", 30) == "CLICKED", "Report window did not expose Apply & Save"

    commands = harness.wait_for_new_log(
        mark,
        lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ),
        timeout=25,
    )
    assert len(commands) == 1 and "|command|ok|" in commands[0], (
        f"Expected exactly one successful command, got {commands!r}; "
        f"recent log: {harness.read_log_lines()[mark:][-12:]!r}"
    )

    actual = selection.getDataArray()
    assert actual == (CONVERTED,), (
        f"Smart Convert wrote {actual!r}, expected {(CONVERTED,)!r}; {commands[0]}"
    )
    after = tuple(snapshot(cell) for cell in (b3, c3, d3))
    # snapshot = (type, formula, string, value, NumberFormat, CellBackColor, note). For a TEXT cell
    # getFormula() returns the text itself, so the changed text legitimately shows up in formula/string/
    # value. The invariant is that the edit changed ONLY the text: cell type, number format, background
    # and note stay identical. The untouched neighbor D3 must be byte-for-byte unchanged.
    def formatting(entry):
        return (entry[0], entry[4], entry[5], entry[6])
    assert formatting(after[0]) == formatting(before[0]), (before, after)
    assert formatting(after[1]) == formatting(before[1]), (before, after)
    assert after[2] == before[2], f"D3 changed: {before[2]!r} -> {after[2]!r}"

    titles = undo.getAllUndoActionTitles()
    assert len(titles) == 1, f"Expected exactly one Undo action, got {titles!r}"
    undo.undo()
    assert selection.getDataArray() == (ORIGINAL,), (
        f"Undo did not restore B3:C3: {selection.getDataArray()!r}"
    )
    assert not undo.isUndoPossible(), undo.getAllUndoActionTitles()
    assert undo.isRedoPossible(), "The undone Smart Convert write must be redoable"
    undo.redo()
    assert selection.getDataArray() == (CONVERTED,), (
        f"Redo did not reapply B3:C3: {selection.getDataArray()!r}"
    )
    assert tuple(snapshot(cell) for cell in (b3, c3, d3))[2] == before[2], "D3 changed after Redo"
    print(f"B3:C3 {ORIGINAL!r} -> {CONVERTED!r} via Smart Convert, one Undo/Redo, D3 preserved; "
          f"command={commands[0]}", flush=True)
    return doc, commands[0]


def run():
    import harness
    from test_upstream_datepicker import current_calc

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for fresh command assertions"
    report_python = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
    with harness.checked_office(timeout=35) as office:
        try:
            doc, command = exercise(harness, office, report_python)
        except Exception as error:
            candidate = current_calc(office)
            if candidate is not None:
                with suppress(Exception):
                    candidate.setModified(False)
            raise RuntimeError("Smart Convert exercise failed") from error
        doc.setModified(False)
        doc.close(True)
    print(f"PASS Smart Convert end to end with one physical Undo and a clean office exit: {command}",
          flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--dialog-click":
        print(click_native_button(args[1]), flush=True)
    elif not args:
        sys.exit(run())
    else:
        sys.exit(f"Unexpected arguments: {args}")
