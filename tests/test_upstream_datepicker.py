"""Physical Calc gate for the pinned upstream Date Picker on private X11 and D-Bus.

Run with the selected office's Python and harness environment. Set
PLUGINHOST_ATSPI_PYTHON to a system interpreter with pyatspi if needed.
"""

from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


PLUGIN = "datepicker"
DEFAULT_DISPLAY = re.compile(r"[0-9]{2}/[0-9]{2}/[0-9]{4}")
ISO_DISPLAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
ISO_FORMAT = "YYYY-MM-DD"


def physical_click(action):
    import pyatspi as at
    from gi.repository import GLib

    def find(node, role, matches, depth=0):
        try:
            current = node.getRoleName()
            if current in role and node.getState().contains(at.STATE_SHOWING) and matches(node):
                return node
            if depth < 16 and current not in ("table", "document spreadsheet", "spreadsheet", "table cell"):
                for index in range(min(node.childCount, 120)):
                    result = find(node[index], role, matches, depth + 1)
                    if result is not None:
                        return result
        except (GLib.Error, IndexError, NotImplementedError):
            pass
        return None

    def visible(role, matches, label, root=None):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            result = find(at.Registry.getDesktop(0) if root is None else root, role, matches)
            if result is not None:
                return result
            time.sleep(0.15)
        raise RuntimeError(f"AT-SPI did not expose visible {label}")

    def click(node):
        x, y, width, height = node.queryComponent().getExtents(at.DESKTOP_COORDS)
        assert min(x, y) >= 0 and min(width, height) > 0, (x, y, width, height)
        # Waiting for pointer movement hangs if it is already at this point.
        subprocess.run(["xdotool", "mousemove",
                        str(x + width // 2), str(y + height // 2), "click", "1"],
                       check=True, timeout=5)

    def date_text(node):
        return node.queryText().getText(0, -1)

    def button(label, root=None):
        return visible(("push button",), lambda node: node.name == label
                       and node.getState().contains(at.STATE_SENSITIVE), label, root)

    if action == "discard":
        alert = visible(("alert",), lambda node: True, "save confirmation")
        click(button("Don’t Save", alert))
        return
    if action == "new-calc":
        start_center = visible(("frame",), lambda node: node.name == "LibreOffice", "Start Center")
        click(button("Calc Spreadsheet", start_center))
        return

    checkbox_label = "Keep cell formatting"
    checkbox = visible(("check box",), lambda node: node.name == checkbox_label, checkbox_label)
    assert not checkbox.getState().contains(at.STATE_CHECKED), "Expected an unchecked default"
    if action == "keep":
        click(checkbox)
        visible(("check box",), lambda node: node.name == checkbox_label
                and node.getState().contains(at.STATE_CHECKED), "checked Keep cell formatting")

    # Read the widget's selected date instead of the system clock. The upstream
    # default uses MM/DD/YYYY, including when the run crosses midnight.
    field = visible(("text", "entry"), lambda node: DEFAULT_DISPLAY.fullmatch(date_text(node)), "date field")
    selected = date_text(field)
    if action == "iso-format":
        expected = default_date(selected).isoformat()
        label = "Select date format"
        click(visible(("combo box",), lambda node: node.name == label, label))
        # WebKit opens the native menu. ISO is the fifth option in the pinned plugin.
        subprocess.run(["xdotool", "key", "--clearmodifiers", "--delay", "100",
                        "Home", "Down", "Down", "Down", "Down", "Return"],
                       check=True, timeout=5)
        preview = visible(("text", "entry"), lambda node: date_text(node) == expected,
                          f"ISO date preview {expected}")
        selected = date_text(preview)
    click(button("Insert date"))
    print(selected)


def snapshot(cell):
    return (
        cell.getType().value, cell.getFormula(), cell.getString(), cell.getValue(),
        cell.NumberFormat, cell.CellBackColor, cell.getAnnotation().getString(),
    )


def format_key(doc, code):
    from com.sun.star.lang import Locale

    formats = doc.getNumberFormats()
    locale = Locale("en", "US", "")
    key = formats.queryKey(code, locale, True)
    return key if key != -1 else formats.addNew(code, locale)


def seed(doc, sheet):
    from com.sun.star.util.NumberFormat import CURRENCY, PERCENT

    cells = tuple(sheet.getCellRangeByName(address) for address in ("B3", "C3", "D3", "E3"))
    target, currency, percent, neighbor = cells
    target.setFormula("=13+29")
    currency.setValue(19.25)
    percent.setValue(0.375)
    neighbor.setFormula("=8+9")
    for cell, code, color, note in zip(
        cells, ('0.00" units"', "[$USD-409]#,##0.00", "0.0%", "0.00"),
        (0xFFCC66, 0x66CCFF, 0x99DDFF, 0xCC99FF),
        ("target note", "currency note", "percent note", "neighbor note"),
    ):
        cell.NumberFormat = format_key(doc, code)
        cell.CellBackColor = color
        sheet.getAnnotations().insertNew(cell.getCellAddress(), note)
    formats = doc.getNumberFormats()
    assert formats.getByKey(currency.NumberFormat).Type & CURRENCY
    assert formats.getByKey(percent.NumberFormat).Type & PERCENT
    return cells


def click_in_system_python(action):
    from test_stage15 import system_command

    return system_command(
        os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3"), "-I",
        str(Path(__file__).resolve()), "--physical-click", action, timeout=30,
    )


def physical_insert(harness, keep, *, iso=False):
    mark = harness.log_mark()
    action = "iso-format" if iso else ("keep" if keep else "default")
    display = click_in_system_python(action)
    pattern = ISO_DISPLAY if iso else DEFAULT_DISPLAY
    assert pattern.fullmatch(display), f"Invalid date read from widget: {display!r}"
    command = harness.wait_for_new_log(
        mark, lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN],
            ["command", "timeout", PLUGIN],
        ),
        timeout=12,
    )
    assert len(command) == 1, f"Expected one fresh Date Picker command result: {command!r}"
    return display, command[0]


def default_date(display):
    month, day, year = map(int, display.split("/"))
    return date(year, month, day)


def date_serial(doc, display):
    selected = date.fromisoformat(display) if ISO_DISPLAY.fullmatch(display) else default_date(display)
    null = doc.getNumberFormatSettings().NullDate
    return (selected - date(null.Year, null.Month, null.Day)).days


def check_dates(cells, before, display, keep, blank_color, doc, *, iso=False):
    from com.sun.star.util.NumberFormat import DATE

    serial = date_serial(doc, display)
    formats = doc.getNumberFormats()
    for address, cell, original in zip(("B3", "C3", "D3", "E3"), cells, before):
        after = snapshot(cell)
        if address == "E3" or (keep and address in ("C3", "D3")):
            assert after == original, (address, original, after)
        else:
            expected_color, expected_note = original[5:] if keep else (blank_color, "")
            assert (after[0], after[2], after[3], *after[5:]) == (
                "VALUE", display, serial, expected_color, expected_note,
            ), (address, after, serial, display, expected_color, expected_note)
            cell_format = formats.getByKey(after[4])
            assert cell_format.Type & DATE, (address, after)
            if iso:
                assert cell_format.FormatString == ISO_FORMAT, (address, cell_format.FormatString)


def store_ods_copy(office, doc, path):
    original_url = doc.getURL()
    undo = doc.getUndoManager()
    titles = undo.getAllUndoActionTitles()
    ods_filter = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    ods_filter.Name = "FilterName"
    ods_filter.Value = "calc8"
    doc.storeToURL(path.as_uri(), (ods_filter,))
    assert path.stat().st_size > 0, f"Empty ODS snapshot: {path}"
    assert doc.getURL() == original_url, f"Saving a copy changed the original model URL: {doc.getURL()}"
    assert undo.getAllUndoActionTitles() == titles, undo.getAllUndoActionTitles()


def ods_state(doc):
    sheet = doc.Sheets[0]
    formats = doc.getNumberFormats()
    state = {}
    for address in ("B3", "C3", "D3", "E3"):
        kind, formula, display, value, key, fill, note = snapshot(sheet.getCellRangeByName(address))
        state[address] = (kind, display, value, formats.getByKey(key).FormatString, fill, note)
        if address == "E3":
            state[address] += (formula,)
    return state


def calc_key(key):
    from test_stage15 import system_command

    windows = system_command("xdotool", "search", "--onlyvisible",
                             "--name", "LibreOffice Calc$").splitlines()
    assert len(windows) == 1, f"Expected one visible Calc window: {windows!r}"
    window = windows[0]
    system_command("xdotool", "windowraise", window, "windowfocus", "--sync", window,
                   "key", "--clearmodifiers", key)


def show_datepicker(harness, office, controller, mark, case):
    harness.show_sidebar_deck(office, controller.Frame)
    handshake = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=14,
    )
    assert handshake, f"{case}: no fresh Date Picker handshake"
    return handshake


def exercise_case(harness, office, doc, case, mark, *, desktop=False, snapshot_path=None):
    wrong_origin = case == "date origin"
    if wrong_origin:
        from com.sun.star.util import Date

        settings = doc.getNumberFormatSettings()
        settings.NullDate = Date(1, 1, 1904)
        origin = settings.NullDate
        assert (origin.Year, origin.Month, origin.Day) == (1904, 1, 1), origin
    sheet = doc.Sheets[0]
    blank_color = sheet.getCellRangeByName("B3").CellBackColor
    cells = seed(doc, sheet)
    before = tuple(map(snapshot, cells))
    keep = case == "keep"
    iso = case == "iso-format"
    oversized = case == "over cap"
    selected = sheet.getCellRangeByName("B3:D88" if oversized else "B3:D3")
    controller = doc.CurrentController
    assert controller.select(selected)
    assert controller.getSelection().getRangeAddress() == selected.getRangeAddress()
    undo = doc.getUndoManager()
    undo.clear()
    handshake = []
    saved_state = None
    if case != "plain":
        handshake = show_datepicker(harness, office, controller, mark, case)
        assert tuple(map(snapshot, cells)) == before, f"{case}: opening sidebar altered the fixture"
    if case not in ("plain", "panel"):
        range_before = selected.getDataArray() if oversized else None
        display, command = physical_insert(harness, keep, iso=iso)
        print(f"{case}: {display}, {command}", flush=True)
        print(f"{case}: assert command result", flush=True)

        if oversized:
            assert "|command|error|" in command and "256" in command, command
            assert selected.getDataArray() == range_before, "Oversized selection changed"
        elif wrong_origin:
            assert "|command|error|" in command and "1899-12-30" in command, command
            assert not undo.isRedoPossible(), "Failed Date Picker command left a redo action"
        else:
            assert "|command|ok|" in command, command
            print(f"{case}: check dates", flush=True)
            check_dates(cells, before, display, keep, blank_color, doc, iso=iso)
            print(f"{case}: check undo titles", flush=True)
            assert len(undo.getAllUndoActionTitles()) == 1, undo.getAllUndoActionTitles()
            if snapshot_path is not None:
                print(f"{case}: read state and store ODS", flush=True)
                saved_state = ods_state(doc)
                store_ods_copy(office, doc, snapshot_path)
            print(f"{case}: undo", flush=True)
            if desktop:
                calc_key("ctrl+z")
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    if not undo.isUndoPossible() and tuple(map(snapshot, cells)) == before:
                        break
                    time.sleep(0.15)
            else:
                undo.undo()
    print(f"{case}: post-case assertions", flush=True)
    assert tuple(map(snapshot, cells)) == before, f"{case}: fixture changed after case"
    assert not undo.isUndoPossible(), f"{case}: unexpected Undo actions remain"
    return handshake, saved_state


def exercise_selection_boundary(harness, office, doc, size, mark):
    from com.sun.star.util.NumberFormat import DATE

    sheet = doc.Sheets[0]
    # B3 starts at zero-based column 1; the sentinel sits one cell past the selection.
    selected = sheet.getCellRangeByPosition(1, 2, size, 2)
    blank_color = selected.getCellByPosition(0, 0).CellBackColor
    cells = seed(doc, sheet)
    sentinel = sheet.getCellByPosition(size + 1, 2)
    sentinel.setFormula("=123+1")
    sentinel.NumberFormat = format_key(doc, "0.00")
    sentinel.CellBackColor = 0x6699CC
    sheet.getAnnotations().insertNew(sentinel.getCellAddress(), "outside selection")

    def format_keys():
        keys = [None] * size
        areas = selected.getCellFormatRanges()
        for index in range(areas.getCount()):
            area = areas.getByIndex(index)
            address = area.getRangeAddress()
            first = address.StartColumn - 1
            width = address.EndColumn - address.StartColumn + 1
            keys[first:first + width] = [area.NumberFormat] * width
        assert None not in keys, f"{size}: incomplete number-format coverage"
        return tuple(keys)

    def state():
        return (selected.getDataArray(), selected.getFormulaArray(), format_keys(),
                tuple(map(snapshot, cells)), snapshot(sentinel))

    before = state()
    controller = doc.CurrentController
    assert controller.select(selected)
    actual = controller.getSelection().getRangeAddress()
    assert actual == selected.getRangeAddress(), actual
    assert (actual.StartColumn, actual.EndColumn, actual.StartRow, actual.EndRow) == (1, size, 2, 2), actual
    undo = doc.getUndoManager()
    undo.clear()
    show_datepicker(harness, office, controller, mark, size)
    assert state() == before, f"{size}: opening Date Picker changed the fixture"
    assert controller.getSelection().getRangeAddress() == actual, f"{size}: selection changed"

    display, command = physical_insert(harness, keep=False)
    print(f"Date Picker {size} cells: {display}, {command}", flush=True)
    if size == 256:
        assert "|command|ok|" in command, command
        serial = date_serial(doc, display)
        assert selected.getDataArray() == ((serial,) * size,), f"{size}: wrong date serials"
        keys = set(format_keys())
        assert len(keys) == 1, keys
        assert doc.getNumberFormats().getByKey(next(iter(keys))).Type & DATE, keys
        for cell in cells:
            after = snapshot(cell)
            assert (after[0], after[2], after[3], *after[5:]) == (
                "VALUE", display, serial, blank_color, "",
            ), after
        assert snapshot(sentinel) == before[-1], "Date Picker changed the adjacent sentinel"
        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1 and not undo.isRedoPossible(), titles
        undo.undo()
        assert undo.isRedoPossible(), "Undo did not leave the Date Picker action available for redo"
    else:
        assert "|command|error|" in command and "256" in command, command
        assert not undo.isRedoPossible(), "Refusal left a redo action"
    assert not undo.isUndoPossible(), f"{size}: unexpected Undo actions remain"
    assert state() == before, f"{size}: original cells were not preserved or restored"


def current_document(office, kind):
    service = {"calc": "com.sun.star.sheet.SpreadsheetDocument",
                "writer": "com.sun.star.text.TextDocument",
                "impress": "com.sun.star.presentation.PresentationDocument"}[kind]
    components = office.desktop.getComponents().createEnumeration()
    while components.hasMoreElements():
        model = components.nextElement()
        if model.supportsService(service):
            return model
    return None


def current_calc(office):
    return current_document(office, "calc")


def open_document_via_ipc(harness, office, kind, path=None):
    if current_document(office, kind) is not None:
        raise RuntimeError(f"Expected no open {kind} model before requesting a fresh document")

    request = f"--{kind}" if path is None else path.as_uri()
    # Match Office.start's profile URL so the request reaches the running office.
    subprocess.run(
        [harness._soffice_executable(), "--norestore", "--nologo", "--nodefault",
         harness.profile_arg(), request],
        env=None if os.name == "nt" else harness.linux_plugin_environment(),
        check=True, timeout=15,
    )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        model = current_document(office, kind)
        if model is not None:
            return model
        time.sleep(0.2)
    raise RuntimeError(f"soffice {request} did not expose a fresh {kind} model within 15 seconds")


def open_calc_via_ipc(harness, office, path=None):
    return open_document_via_ipc(harness, office, "calc", path)


def run_case(harness, office, case, *, snapshot_path=None):
    from com.sun.star.util import CloseVetoException

    mark = harness.log_mark()
    doc = open_calc_via_ipc(harness, office)
    try:
        if case in (256, 257):
            exercise_selection_boundary(harness, office, doc, case, mark)
        else:
            _, saved_state = exercise_case(harness, office, doc, case, mark, snapshot_path=snapshot_path)
    finally:
        print(f"{case}: close", flush=True)
        doc.setModified(False)
        try:
            doc.close(True)
        except CloseVetoException:
            if snapshot_path is not None:
                raise
            doc.dispose()

    if snapshot_path is not None:
        print(f"{case}: reopen {snapshot_path}", flush=True)
        reopened = open_calc_via_ipc(harness, office, snapshot_path)
        try:
            assert reopened != doc, "The original Calc model was reused"
            assert reopened.getURL() == snapshot_path.as_uri(), reopened.getURL()
            print(f"{case}: read reopened state", flush=True)
            actual = ods_state(reopened)
            assert actual == saved_state, (saved_state, actual)
        finally:
            print(f"{case}: close reopened", flush=True)
            reopened.setModified(False)
            reopened.close(True)
        print("ISO date ODS reopen verified: B3:D3 dates and E3 sentinel", flush=True)


def check_control_log(harness, mark, mode):
    forbidden = {("factory", "createUIElement"), ("panel", "created"),
                 ("webhost", "created"), ("protocol", "handshake")}
    for line in harness.read_log_lines()[mark:]:
        event = tuple(line.split("|", 3)[1:3])
        assert event[:1] != ("command",) and (mode != "plain" or event not in forbidden), (
            f"Date Picker cycle {mode}: contaminated control: {line}"
        )


@contextmanager
def clear_modified_on_failure(doc):
    try:
        yield
    except Exception:
        try:
            doc.setModified(False)
        except Exception as cleanup_error:
            print(f"Date Picker fixture cleanup failed: {cleanup_error}", file=sys.stderr, flush=True)
        raise


def run_cycles(harness, office, mode, count, startup_mark):
    mark = startup_mark
    doc = office.new_document("calc")
    seen_handshakes = set()
    for index in range(1, count + 1):
        progress = f"cycle {mode} {index}/{count}"
        case = "default" if mode == "action" else mode
        with clear_modified_on_failure(doc):
            handshake, _ = exercise_case(harness, office, doc, case, mark)
            if mode == "panel":
                sessions = {line.split("|", 3)[3] for line in handshake}
                assert len(sessions) == 1 and not sessions & seen_handshakes, (
                    f"{progress}: expected a fresh Date Picker session: {handshake}"
                )
                seen_handshakes.update(sessions)
            if mode != "action":
                check_control_log(harness, startup_mark, mode)
        doc.setModified(False)
        print(f"{progress}: close", flush=True)
        doc.close(True)
        mark = harness.log_mark()
        print(f"{progress}: new", flush=True)
        doc = office.new_document("calc")
        with clear_modified_on_failure(doc):
            assert doc.Sheets[0].getCellRangeByName("B3").getFormula() == "", (
                f"{progress}: reopened Calc did not contain a blank B3"
            )
            if mode != "action":
                check_control_log(harness, startup_mark, mode)
        print(f"PASS Date Picker {progress}", flush=True)


def run_desktop_cycle(harness, office, mark):
    first = open_calc_via_ipc(harness, office)
    with clear_modified_on_failure(first):
        exercise_case(harness, office, first, "desktop first", mark, desktop=True)
        assert first.isModified(), "Expected an unsaved fixture before physical close"
    calc_key("ctrl+w")
    click_in_system_python("discard")
    deadline = time.monotonic() + 8
    while current_calc(office) is not None:
        assert time.monotonic() < deadline, "Calc model remained after discarding the first fixture"
        time.sleep(0.15)

    mark = harness.log_mark()
    click_in_system_python("new-calc")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        second = current_calc(office)
        if second is not None:
            break
        time.sleep(0.2)
    else:
        raise RuntimeError("Start Center did not open Calc on the original desktop")

    try:
        sheet = second.Sheets[0]
        assert all(sheet.getCellRangeByName(address).getType().value == "EMPTY"
                   for address in ("B3", "C3", "D3", "E3")), "Expected a blank second Calc fixture"
        exercise_case(harness, office, second, "desktop second", mark, desktop=True)
    finally:
        second.setModified(False)
    print("PASS Date Picker desktop-cycle: Calc → Don’t Save → Start Center → Calc", flush=True)


def run(mode=None, count=0):
    import harness

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    if mode is not None:
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for cycle assertions"
        startup_mark = harness.log_mark()
    with harness.checked_office() as office:
        if mode == "desktop":
            run_desktop_cycle(harness, office, startup_mark)
        elif mode == "selection-boundary":
            for size in (256, 257):
                run_case(harness, office, size)
        elif mode == "iso-format":
            with TemporaryDirectory(prefix="pluginhost-datepicker-") as directory:
                run_case(harness, office, mode, snapshot_path=Path(directory).resolve() / "datepicker.ods")
            print("PASS Date Picker iso-format", flush=True)
        elif mode is not None:
            run_cycles(harness, office, mode, count, startup_mark)
        else:
            for case in ("default", "keep", "over cap", "date origin"):
                run_case(harness, office, case)
                print(f"PASS Date Picker {case}", flush=True)
    if mode == "selection-boundary":
        print("PASS Date Picker selection boundary: 256 inserted and undone, 257 refused", flush=True)


def parse_cycle(args):
    import argparse

    parser = argparse.ArgumentParser(usage="%(prog)s --cycle {plain,panel,action} N")
    parser.add_argument("mode", choices=("plain", "panel", "action"))
    parser.add_argument("count", type=int, metavar="N")
    options = parser.parse_args(args)
    if not 1 <= options.count <= 20:
        parser.error("N must be between 1 and 20")
    return options.mode, options.count


if __name__ == "__main__":
    if (len(sys.argv) == 3 and sys.argv[1] == "--physical-click"
            and sys.argv[2] in ("default", "keep", "discard", "new-calc", "iso-format")):
        physical_click(sys.argv[2])
    elif len(sys.argv) == 1:
        run()
    elif sys.argv[1:] == ["--desktop-cycle"]:
        run("desktop")
    elif sys.argv[1:] == ["--selection-boundary"]:
        run("selection-boundary")
    elif sys.argv[1:] == ["--iso-format"]:
        run("iso-format")
    elif sys.argv[1] == "--cycle":
        run(*parse_cycle(sys.argv[2:]))
    else:
        sys.exit(f"Unexpected arguments: {sys.argv[1:]}")
