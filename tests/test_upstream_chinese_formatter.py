"""Physical Calc gate for width conversion and Settings in the pinned Chinese Formatter.

Run with the selected office's Python, a fresh private profile with the OXT,
and private X11 and D-Bus with accessibility enabled. Set PLUGINHOST_PLUGINS_DIR
to the pinned marketplace content and PLUGINHOST_PLUGIN=chineseautoformattool.
Pass --half-width to test Force Half-width instead of the default Force Full-width.
Pass --settings to probe whether the punctuation rules form opens and can be dismissed.
Pass --shutdown-with-settings to terminate Calc with the full Settings form still open.
Pass --comma-off to disable Comma in Settings before testing Force Full-width.
Pass --restart-comma-off to verify that Comma stays off after restarting Calc with the same ODS.
"""

from contextlib import suppress
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


PLUGIN = "chineseautoformattool"
FULL_WIDTH_BUTTON = "Force Full-width"
HALF_WIDTH_BUTTON = "Force Half-width"
SETTINGS_BUTTON = "Settings"
SETTINGS_CONTROLS = {"Select all", "Invert selection"}
SETTINGS_DIALOG = "native Settings dialog"
SETTINGS_SAVE = "Save"
SETTINGS_FORM = SETTINGS_CONTROLS | {SETTINGS_DIALOG, SETTINGS_SAVE}
SETTINGS_PASSED = "OPENED, REOPENED WITH RETURN, AND CLOSED"
SETTINGS_LEFT_OPEN = "FULL SETTINGS FORM LEFT OPEN"
COMMA_CHECKBOX = "Comma"
COMMA_OFF_PASSED = "COMMA UNCHECKED, SAVED, AND VERIFIED AFTER REOPEN"
COMMA_SAVED = "COMMA CHANGED FROM CHECKED TO UNCHECKED AND SAVED"
COMMA_RESTORED = "COMMA VERIFIED UNCHECKED AFTER CALC RESTART"
SETTINGS_NOTICE = "Settings could not complete."
HALF_WIDTH_TEXT = ("你好,世界!", "中文?")
FULL_WIDTH_TEXT = ("你好，世界！", "中文？")
COMMA_OFF_TEXT = ("你好,世界！", "中文？")


REPORT_APPLY = "Apply & Save"
REPORT_CANCEL = "Cancel"


def click_native_dialog_button(name, *, expect_dialog=True, timeout=25):
    """Click a native GTK dialog button (the PluginWindow buttons) by name.

    Returns "CLICKED" when a visible, sensitive push button with this name was clicked, or
    "NOT FOUND" when the dialog never appeared. Raises when the dialog appeared without the
    button, which would mean the host built a different dialog than the plugin asked for.
    """
    import pyatspi as at
    from gi.repository import GLib

    def find():
        dialogs = []
        target = []

        def walk(node, depth=0):
            try:
                role = node.getRoleName()
                name_ = node.name
                state = node.getState()
                if role in ("dialog", "frame") and state.contains(at.STATE_VISIBLE):
                    dialogs.append(name_)
                if (role == "push button" and name_ == name and state.contains(at.STATE_VISIBLE)
                        and state.contains(at.STATE_SHOWING) and state.contains(at.STATE_SENSITIVE)):
                    target.append(node)
                    return
                if depth < 14:
                    for index in range(min(node.childCount, 80)):
                        walk(node[index], depth + 1)
                        if target:
                            return
            except (GLib.Error, IndexError, NotImplementedError):
                pass

        walk(at.Registry.getDesktop(0))
        return target, dialogs

    deadline = time.monotonic() + timeout
    saw_dialog = False
    while time.monotonic() < deadline:
        target, dialogs = find()
        saw_dialog |= bool(dialogs)
        if target:
            x, y, width, height = target[0].queryComponent().getExtents(at.DESKTOP_COORDS)
            if min(x, y) >= 0 and min(width, height) > 0:
                subprocess.run(["xdotool", "mousemove", str(x + width // 2),
                                str(y + height // 2), "click", "1"], check=True, timeout=5)
                return "CLICKED"
        time.sleep(0.15)
    if expect_dialog and saw_dialog:
        raise RuntimeError(f"Native dialog was visible but {name!r} was not clickable")
    return "NOT FOUND"


def physical_click(button_name, *, settings_option=None, leave_settings_open=False):
    import pyatspi as at
    from gi.repository import GLib

    def has_notice(node):
        if node.name == SETTINGS_NOTICE:
            return True
        try:
            text = node.queryText()
            return (text.characterCount == len(SETTINGS_NOTICE)
                    and text.getText(0, text.characterCount) == SETTINGS_NOTICE)
        except (GLib.Error, NotImplementedError):
            return False

    def find_targets(names, *, dialogs=None):
        found = {}

        def walk(node, depth=0, in_web=False, in_settings=False):
            try:
                role = node.getRoleName()
                in_web = in_web or role == "document web"
                settings_dialog = (
                    SETTINGS_DIALOG in names and role in ("dialog", "frame")
                    and node.name == SETTINGS_BUTTON
                )
                if settings_dialog and dialogs is not None and len(dialogs) < 3:
                    dialogs.append(node)
                in_settings = in_settings or settings_dialog
                button = role == "push button" and node.name != SETTINGS_NOTICE and node.name in names
                if button:
                    if node.name == SETTINGS_SAVE:
                        button = in_settings and not in_web
                    elif node.name in SETTINGS_CONTROLS:
                        button = in_settings and in_web
                    else:
                        button = in_web
                comma = (in_settings and in_web and role == "check box"
                         and COMMA_CHECKBOX in names and node.name == COMMA_CHECKBOX)
                notice = in_web and SETTINGS_NOTICE in names and role not in ("push button", "document web")
                if settings_dialog or button or comma or notice:
                    state = node.getState()
                    if state.contains(at.STATE_VISIBLE) and state.contains(at.STATE_SHOWING):
                        if settings_dialog:
                            found.setdefault(SETTINGS_DIALOG, node)
                        elif button and (node.name in SETTINGS_CONTROLS or state.contains(at.STATE_SENSITIVE)):
                            found.setdefault(node.name, node)
                        elif comma and state.contains(at.STATE_SENSITIVE) and state.contains(at.STATE_ENABLED):
                            found.setdefault(COMMA_CHECKBOX, node)
                        elif notice and has_notice(node):
                            found.setdefault(SETTINGS_NOTICE, node)
                if depth < 16 and role not in ("table", "document spreadsheet", "spreadsheet", "table cell"):
                    for index in range(min(node.childCount, 120)):
                        if found.keys() == names:
                            return
                        walk(node[index], depth + 1, in_web, in_settings)
            except (GLib.Error, IndexError, NotImplementedError):
                pass

        walk(at.Registry.getDesktop(0))
        return found

    def settings_snapshot(dialogs):
        entries = []
        has_web_document = False
        remaining = 200
        truncated = False
        traversal_errors = 0

        def walk(node, depth=0, in_web=False):
            nonlocal has_web_document, remaining, truncated, traversal_errors
            if remaining == 0:
                truncated = True
                return
            remaining -= 1
            try:
                role = node.getRoleName()
                in_web = in_web or role == "document web"
                has_web_document |= role == "document web"
                name = node.name
                if len(entries) < 12 and (
                    depth == 0 or role == "document web" or name in SETTINGS_FORM
                    or name == COMMA_CHECKBOX or has_notice(node)
                ):
                    state = node.getState()
                    entries.append((role, name[:80] if name else "", in_web,
                                    state.contains(at.STATE_VISIBLE), state.contains(at.STATE_SHOWING)))
                count = node.childCount
                if depth == 12 or count > 40:
                    truncated |= count > 0
                if depth < 12:
                    for index in range(min(count, 40)):
                        walk(node[index], depth + 1, in_web)
                        if remaining == 0:
                            truncated = True
                            break
            except (GLib.Error, IndexError, NotImplementedError):
                traversal_errors += 1

        for dialog in dialogs:
            walk(dialog)
        return (f"Settings subtree snapshot: dialogs={len(dialogs)}, document web={has_web_document}, "
                f"truncated={truncated}, traversal errors={traversal_errors}, "
                f"entries (role, name, in web, visible, showing)={entries!r}")

    def poll_targets(names, timeout, *, dialogs=None):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if dialogs is not None:
                dialogs.clear()
            yield find_targets(names, dialogs=dialogs)
            time.sleep(0.15)

    def click_at_extents(button):
        x, y, width, height = button.queryComponent().getExtents(at.DESKTOP_COORDS)
        if min(x, y) < 0 or min(width, height) <= 0:
            return False
        subprocess.run(["xdotool", "mousemove", str(x + width // 2),
                        str(y + height // 2), "click", "1"], check=True, timeout=5)
        return True

    settings = button_name == SETTINGS_BUTTON
    settings_targets = SETTINGS_FORM | {SETTINGS_NOTICE}
    if settings_option:
        settings_targets.add(COMMA_CHECKBOX)
    names = {button_name} | (settings_targets if settings else set())

    for targets in poll_targets(names, 8):
        button = targets.get(button_name)
        if button is not None:
            if settings and (stale := settings_targets & targets.keys()):
                raise RuntimeError(f"Settings evidence was already visible before clicking: {sorted(stale)!r}")
            if click_at_extents(button):
                break
    else:
        raise RuntimeError(f"AT-SPI did not expose a clickable {button_name!r} in a visible WebKit document")

    if not settings:
        return

    observed = set()
    dialogs = []

    def wait_for_form():
        for targets in poll_targets(settings_targets, 6, dialogs=dialogs):
            observed.update(targets)
            if SETTINGS_FORM <= targets.keys():
                return targets
        return None

    def require_closed(action):
        for targets in poll_targets(names, 5):
            observed.update(targets)
            if SETTINGS_BUTTON in targets and not SETTINGS_FORM & targets.keys():
                break
        else:
            raise RuntimeError(f"Could not verify the Settings form closed after {action}")
        if SETTINGS_NOTICE in observed:
            raise RuntimeError(f"Both the Settings form and the error notice were visible: {SETTINGS_NOTICE}")

    opened = wait_for_form()
    if leave_settings_open:
        if opened is None:
            raise RuntimeError(f"Full Settings form did not open: observed={sorted(observed)!r}; "
                               f"{settings_snapshot(dialogs)}")
        if SETTINGS_NOTICE in observed:
            raise RuntimeError(f"Both the Settings form and the error notice were visible: {SETTINGS_NOTICE}")
        print(SETTINGS_LEFT_OPEN)
        return
    if opened is None:
        if observed & SETTINGS_FORM:
            raise RuntimeError(f"Only part of the Settings form was visible: {sorted(observed)!r}. "
                               f"{settings_snapshot(dialogs)}")
        print(SETTINGS_NOTICE if SETTINGS_NOTICE in observed else "NOT OPENED")
        return

    def escape():
        subprocess.run(["xdotool", "key", "Escape"], check=True, timeout=5)
        require_closed("Escape")

    def save(form):
        if not click_at_extents(form[SETTINGS_SAVE]):
            raise RuntimeError("AT-SPI did not expose clickable extents for Settings Save")
        require_closed("Save")

    def require_comma(checked, phase):
        state_name = "checked" if checked else "unchecked"
        observed_state = "missing or not actionable"
        for targets in poll_targets(settings_targets, 5):
            checkbox = targets.get(COMMA_CHECKBOX)
            if checkbox is not None:
                actual = checkbox.getState().contains(at.STATE_CHECKED)
                if actual == checked:
                    return checkbox
                observed_state = "checked" if actual else "unchecked"
        raise RuntimeError(f"{phase}: expected Comma {state_name}, found {observed_state}")

    if settings_option == "--verify-comma-off":
        require_comma(False, "After restarting Calc")
        escape()
        print(COMMA_RESTORED)
        return

    if settings_option:
        comma = require_comma(True, "Before clicking Comma")
        if not click_at_extents(comma):
            raise RuntimeError("AT-SPI did not expose clickable extents for the Settings Comma checkbox")
        require_comma(False, "After clicking Comma")
        save(opened)
        if settings_option == "--save-comma-off":
            print(COMMA_SAVED)
            return
    else:
        escape()

    # Send Return to the current focus without clicking or activating a window.
    observed.clear()
    subprocess.run(["xdotool", "key", "Return"], check=True, timeout=5)
    reopened = wait_for_form()
    if reopened is None:
        action = "Save" if settings_option else "Escape"
        raise RuntimeError(f"Return did not reopen the Settings form after {action}: {sorted(observed)!r}. "
                           f"{settings_snapshot(dialogs)}")
    if settings_option:
        require_comma(False, "After reopening Settings with Return")
        escape()
        print(COMMA_OFF_PASSED)
    else:
        save(reopened)
        print(SETTINGS_PASSED)


def exercise(harness, office, doc, button_name, original_text, formatted_text, *,
             settings_option=None, saved_path=None, panel_mark=None):
    from test_calc_ragged_write import check_shortcut
    from test_stage15 import system_command
    from test_upstream_datepicker import format_key, snapshot

    controller = doc.getCurrentController()
    sheet = controller.getActiveSheet()
    selection = sheet.getCellRangeByName("B3:C3")
    cells = tuple(sheet.getCellRangeByName(address) for address in ("B3", "C3", "D3"))
    target, _, neighbor = cells
    target_code = "0.000"
    neighbor_code = '0.00" units"'
    target_note = "Existing note on B3"
    saving = settings_option == "--save-comma-off"
    if saved_path is None or saving:
        selection.setDataArray((original_text,))
        target.NumberFormat = format_key(doc, target_code)
        target.CellBackColor = 0xFFCC66
        sheet.getAnnotations().insertNew(target.getCellAddress(), target_note)
        neighbor.setFormula("=13+29")
        neighbor.NumberFormat = format_key(doc, neighbor_code)
        neighbor.CellBackColor = 0x66CCFF
        sheet.getAnnotations().insertNew(neighbor.getCellAddress(), "Existing note on D3")

    handshake = f"|protocol|handshake|{PLUGIN}|"
    if saved_path is not None:
        from test_stage9 import path_token

        url = saved_path.as_uri()
        if saving:
            assert not any(handshake in line for line in harness.read_log_lines()[panel_mark:]), (
                "Formatter started before the first ODS save"
            )
            filter_name = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
            filter_name.Name = "FilterName"
            filter_name.Value = "calc8"
            doc.storeAsURL(url, (filter_name,))
        assert saved_path.is_file() and doc.getURL() == url, (saved_path, doc.getURL())
        handshake += path_token(url)

    def contents():
        return tuple(snapshot(cell) for cell in cells)

    def assert_contents(phase, expected, actual):
        assert actual == expected, f"{phase}: expected {expected!r}, got {actual!r}"

    before = contents()
    assert selection.getDataArray() == (original_text,), before
    formats = doc.getNumberFormats()
    assert formats.getByKey(target.NumberFormat).FormatString == target_code, before[0]
    assert before[0][5:] == (0xFFCC66, target_note), before[0]
    assert neighbor.getFormula() == "=13+29" and neighbor.getValue() == 42, before[-1]
    assert formats.getByKey(neighbor.NumberFormat).FormatString == neighbor_code, before[-1]
    assert before[-1][5:] == (0x66CCFF, "Existing note on D3"), before[-1]
    assert controller.select(selection), "Could not select B3:C3"
    assert controller.getSelection().getRangeAddress() == selection.getRangeAddress()

    undo = doc.getUndoManager()
    undo.clear()
    if panel_mark is None:
        panel_mark = harness.log_mark()
    harness.show_sidebar_deck(office, controller.getFrame())
    handshakes = harness.wait_for_new_log(panel_mark, lambda line: handshake in line, timeout=14)
    assert handshakes, f"No fresh {PLUGIN} handshake: {harness.read_log_lines()[panel_mark:][-12:]!r}"
    assert_contents("Opening the panel", before, contents())
    assert not undo.isUndoPossible(), undo.getAllUndoActionTitles()
    if saved_path is not None:
        print(f"ODS {doc.getURL()} handshake: {handshakes[0]}", flush=True)

    def click_panel_button(name, *options, timeout):
        return system_command(os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3"), "-I",
                              str(Path(__file__).resolve()), "--physical-click", name, *options,
                              timeout=timeout)

    settings_probe = button_name == SETTINGS_BUTTON
    if settings_probe or settings_option:
        assert not undo.isRedoPossible(), undo.getAllRedoActionTitles()
        history_before = (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles())
        mark = harness.log_mark()
        try:
            options = (settings_option,) if settings_option else ()
            result = click_panel_button(SETTINGS_BUTTON, *options, timeout=70 if settings_option else 55)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            result = f"INCONCLUSIVE: {error}"

        assert_contents("After Settings", before, contents())
        assert not undo.isUndoPossible() and not undo.isRedoPossible(), "Settings changed Undo/Redo availability"
        assert_contents("Undo/Redo history after Settings", history_before,
                        (undo.getAllUndoActionTitles(), undo.getAllRedoActionTitles()))
        fresh = harness.read_log_lines()[mark:]
        if settings_probe:
            if result == SETTINGS_PASSED:
                return 0, "PASS Settings form opened, closed with Escape, reopened with Return, and closed with Save"
            if result == SETTINGS_NOTICE:
                return 1, f"Settings NOT OPENED (visible error: {result!r}); fresh host log: {fresh[-12:]!r}"
            if result == "NOT OPENED":
                result = "NOT OPENED (INCONCLUSIVE: neither the form nor the error notice was visible)"
            return 2, f"Settings {result}; fresh host log: {fresh[-12:]!r}"
        expected = {"--save-comma-off": COMMA_SAVED, "--verify-comma-off": COMMA_RESTORED}.get(
            settings_option, COMMA_OFF_PASSED,
        )
        if result != expected:
            raise RuntimeError(f"Settings expected {expected!r}, got {result!r}; fresh host log: {fresh[-12:]!r}")
        assert controller.getSelection().getRangeAddress() == selection.getRangeAddress(), (
            "Settings changed the selected Calc range before conversion"
        )
        print(f"{result}; B3:C3 and D3 unchanged, Undo/Redo unchanged", flush=True)
        if saving:
            return None

    mark = harness.log_mark()
    try:
        click_panel_button(button_name, timeout=25)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"{error}\nFresh panel log: {harness.read_log_lines()[panel_mark:][-12:]!r}") from error

    commands = harness.wait_for_new_log(
        mark, lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ), timeout=12,
    )
    assert len(commands) == 1 and "|command|ok|" in commands[0], (
        f"Expected one fresh successful command: {commands!r}; "
        f"recent log: {harness.read_log_lines()[mark:][-12:]!r}"
    )
    actual = selection.getDataArray()
    assert actual == (formatted_text,), (
        f"{button_name}: B3:C3 expected {(formatted_text,)!r}, got {actual!r}; {commands[0]}"
    )
    after = contents()
    for address, original, converted in zip(("B3", "C3"), before, after):
        assert converted[0] == "TEXT", f"{address} lost TEXT type: {converted!r}"
        assert_contents(f"{address} number format, fill, and note", original[4:], converted[4:])
    assert_contents("D3 after conversion", before[-1], after[-1])
    titles = undo.getAllUndoActionTitles()
    assert len(titles) == 1, f"Expected a single Undo action: {titles!r}"

    number_format, fill, note = after[0][4:]
    print(f"{button_name} before Ctrl+Z: B3:C3={actual[0]!r}, B3 format={number_format}, fill={fill:#08x}, "
          f"note={note!r}, D3 unchanged, "
          f"Undo actions={titles!r}, command={commands[0]}", flush=True)
    check_shortcut(undo, contents, assert_contents, "ctrl+z", "after Undo", before, (False, True))
    check_shortcut(undo, contents, assert_contents, "ctrl+y", "after Redo", after, (True, False))
    assert_contents("Undo history after Redo", titles, undo.getAllUndoActionTitles())
    return commands[0]


def run(button_name, *, comma_off=False, restart_comma_off=False, shutdown_with_settings=False):
    import harness
    from test_upstream_datepicker import open_calc_via_ipc

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for fresh command assertions"
    if restart_comma_off:
        return run_restart(harness, open_calc_via_ipc)
    if shutdown_with_settings:
        return run_settings_shutdown(harness, open_calc_via_ipc)
    original_text, formatted_text = (
        (FULL_WIDTH_TEXT, HALF_WIDTH_TEXT) if button_name == HALF_WIDTH_BUTTON
        else (HALF_WIDTH_TEXT, COMMA_OFF_TEXT if comma_off else FULL_WIDTH_TEXT)
    )
    with harness.checked_office(timeout=30) as office:
        doc = open_calc_via_ipc(harness, office)
        try:
            command = exercise(harness, office, doc, button_name, original_text, formatted_text,
                               settings_option="--comma-off" if comma_off else None)
        except Exception as error:
            with suppress(Exception):
                doc.setModified(False)
            # contextlib assigns __traceback__ on exceptions leaving checked_office.
            # A pyuno exception rejects that assignment, so chain it to a Python exception.
            raise RuntimeError(f"Chinese Formatter {button_name} exercise failed") from error
        doc.setModified(False)
        doc.close(True)
    if button_name == SETTINGS_BUTTON:
        status, message = command
        print(f"{message}; B3:C3 and D3 unchanged, Undo/Redo unchanged, clean office exit", flush=True)
        return status
    print(f"PASS {button_name} in B3:C3 with notes and formatting preserved, unchanged D3, "
          f"physical Ctrl+Z/Ctrl+Y, and clean exit: {command}",
          flush=True)


def run_settings_shutdown(harness, open_calc_via_ipc):
    from test_stage15 import system_command

    mark = harness.log_mark()
    with harness.checked_office(timeout=30) as office:
        try:
            doc = open_calc_via_ipc(harness, office)
            assert not doc.getURL() and not doc.isModified(), "Expected an unmodified scratch Calc document"
            harness.show_sidebar_deck(office, doc.getCurrentController().getFrame())
            handshakes = harness.wait_for_new_log(
                mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=14,
            )
            assert handshakes, f"No fresh {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}"
            result = system_command(os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3"), "-I",
                                    str(Path(__file__).resolve()), "--physical-click", SETTINGS_BUTTON,
                                    "--shutdown-with-settings", timeout=30)
            assert result == SETTINGS_LEFT_OPEN, f"Expected full Settings form, got {result!r}"
            assert not doc.isModified(), "Settings changed the scratch Calc document"
            print("Shutdown precondition confirmed: full Settings form open and scratch Calc unmodified "
                  "before remote Desktop.terminate", flush=True)
        except Exception as error:
            raise RuntimeError(f"Chinese Formatter Settings shutdown precondition failed: {error}") from error
    print("PASS remote Desktop.terminate with the full Settings form open and scratch Calc unmodified, "
          "clean exit and no new crash dumps", flush=True)


def run_restart(harness, open_calc_via_ipc):
    from measure_panel_cost import office_pid

    with TemporaryDirectory(prefix="chinese-formatter-") as directory:
        path = Path(directory).resolve() / "restart.ods"
        previous_pid = None
        for settings_option in ("--save-comma-off", "--verify-comma-off"):
            # Mark before the office starts, since Calc may restore the deck on load.
            mark = harness.log_mark()
            with harness.checked_office(timeout=30) as office:
                pid = office_pid(office.proc.pid)
                assert pid != previous_pid, f"Reused soffice.bin process {pid}"
                doc = open_calc_via_ipc(harness, office, path if previous_pid is not None else None)
                try:
                    command = exercise(
                        harness, office, doc, FULL_WIDTH_BUTTON, HALF_WIDTH_TEXT, COMMA_OFF_TEXT,
                        settings_option=settings_option, saved_path=path, panel_mark=mark,
                    )
                    doc.setModified(False)
                    doc.close(True)
                except Exception as error:
                    with suppress(Exception):
                        doc.setModified(False)
                    raise RuntimeError(f"Chinese Formatter restart phase {settings_option} failed") from error
            print(f"{settings_option}: soffice.bin PID={pid}, clean exit", flush=True)
            previous_pid = pid
        print(f"PASS Comma stayed off for {path.as_uri()} across Calc restart, with physical "
              f"Force Full-width, Ctrl+Z/Ctrl+Y, notes, formatting and neighbor checks: {command}",
              flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if (len(args) == 2 and args[0] == "--physical-click"
            and args[1] in (FULL_WIDTH_BUTTON, HALF_WIDTH_BUTTON, SETTINGS_BUTTON, "Smart Convert")):
        physical_click(args[1])
    elif len(args) == 2 and args[0] == "--dialog-click" and args[1] in (REPORT_APPLY, REPORT_CANCEL):
        print(click_native_dialog_button(args[1]), flush=True)
    elif len(args) == 3 and args[:2] == ["--dialog-click", REPORT_APPLY] and args[2] == "--expect-none":
        print(click_native_dialog_button(REPORT_APPLY, expect_dialog=False), flush=True)
    elif (len(args) == 3 and args[:2] == ["--physical-click", SETTINGS_BUTTON]
          and args[2] in ("--comma-off", "--save-comma-off", "--verify-comma-off")):
        physical_click(SETTINGS_BUTTON, settings_option=args[2])
    elif args == ["--restart-comma-off"]:
        run(FULL_WIDTH_BUTTON, restart_comma_off=True)
    elif args == ["--comma-off"]:
        run(FULL_WIDTH_BUTTON, comma_off=True)
    elif args == ["--physical-click", SETTINGS_BUTTON, "--shutdown-with-settings"]:
        physical_click(SETTINGS_BUTTON, leave_settings_open=True)
    elif args == ["--shutdown-with-settings"]:
        run(SETTINGS_BUTTON, shutdown_with_settings=True)
    elif args == ["--settings"]:
        sys.exit(run(SETTINGS_BUTTON))
    elif args == ["--half-width"]:
        run(HALF_WIDTH_BUTTON)
    elif not args:
        run(FULL_WIDTH_BUTTON)
    else:
        sys.exit(f"Unexpected arguments: {args}")
