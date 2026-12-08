"""Manual Writer gate for one pinned upstream sample on private X11 and D-Bus.

Run with the selected office's Python and harness environment. The search and
replace action also needs accessibility enabled and pyatspi available to
PLUGINHOST_ATSPI_PYTHON (defaults to /usr/bin/python3).
"""

import os
from pathlib import Path
import sys
import time


FIELDS = (("First name", "Ada"), ("Last name", "Lovelace"), ("Address", "12 St James Square"))
SAMPLES = {
    "helloworld": ("", "Hello world!", 1),
    "helloworld-selection": ("before sample after", "before Hello world! after", 1),
    "example_search_replace": (
        "%FIRST_NAME% %LAST_NAME% %ADDRESS%",
        " ".join(value for _, value in FIELDS),
        len(FIELDS),
    ),
    "example_search_replace-repeat": (
        "%FIRST_NAME% %LAST_NAME% %ADDRESS% / %first_name% %last_name% %address% / "
        "%FIRST_NAME% %LAST_NAME% %ADDRESS%",
        "{0} {1} {2} / %first_name% %last_name% %address% / {0} {1} {2}".format(
            *(value for _, value in FIELDS)
        ),
        len(FIELDS),
    ),
}


def fill_and_submit():
    import pyatspi
    from gi.repository import GLib
    from test_stage15 import system_command

    def find(node, name, roles):
        try:
            if node.getRole() in roles:
                state = node.getState()
                if (state.contains(pyatspi.STATE_VISIBLE) and state.contains(pyatspi.STATE_SHOWING)
                        and (node.name == name or f"placeholder-text:{name}" in node.getAttributes())):
                    return node
            for child in node:
                match = find(child, name, roles)
                if match is not None:
                    return match
        except (GLib.Error, NotImplementedError):
            pass
        return None

    def visible_node(name, *roles):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            match = find(pyatspi.Registry.getDesktop(0), name, roles)
            if match is not None:
                return match
            time.sleep(0.1)
        raise RuntimeError(f"AT-SPI did not expose visible {name!r}")

    def click(node):
        x, y, width, height = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
        if min(x, y) < 0 or min(width, height) <= 0:
            raise RuntimeError(f"invalid screen bounds {(x, y, width, height)}")
        system_command("xdotool", "mousemove", "--sync", str(x + width // 2),
                       str(y + height // 2), "click", "1")

    for name, value in FIELDS:
        try:
            entry = visible_node(name, pyatspi.ROLE_ENTRY, pyatspi.ROLE_TEXT)
            click(entry)
            system_command("xdotool", "type", "--clearmodifiers", "--", value)
            deadline = time.monotonic() + 2
            text = entry.queryText()
            while True:
                actual = text.getText(0, -1)
                if actual == value:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"read back {actual!r}, expected {value!r}")
                time.sleep(0.1)
        except Exception as error:
            raise RuntimeError(f"field {name!r}: {error or type(error).__name__}") from error
    try:
        click(visible_node("OK", pyatspi.ROLE_PUSH_BUTTON))
    except Exception as error:
        raise RuntimeError(f"button 'OK': {error or type(error).__name__}") from error


def run(case):
    from test_stage15 import system_command

    template, expected, command_count = SAMPLES[case]
    plugin = case.split("-", 1)[0]
    check_close = plugin == "example_search_replace"
    os.environ["PLUGINHOST_PLUGIN"] = plugin
    office = doc = observed = None
    phase = "starting isolated Writer"
    try:
        import harness

        mark = harness.log_mark()
        errors = (f"|command|error|{plugin}|", f"|command|timeout|{plugin}|")
        command_ok = f"|command|ok|{plugin}"
        close_event = f"protocol|close|{plugin}|"

        def fresh_log():
            return harness.read_log_lines()[mark:]

        def first_error(lines):
            return next((line for line in lines if any(error in line for error in errors)), None)

        office = harness.Office()
        office.start()
        doc = office.new_document("writer")
        if template:
            doc.getText().setString(template)
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        if case == "helloworld-selection":
            phase = "selecting 'sample' in Writer"
            cursor = controller.getViewCursor()
            cursor.gotoStart(False)
            cursor.goRight(len("before "), False)
            cursor.goRight(len("sample"), True)
            selected = cursor.getString()
            if selected != "sample":
                raise RuntimeError(f"Writer selection is {selected!r}, expected 'sample'")
        phase = "activating the plugin deck"
        harness.show_sidebar_deck(office, frame)
        handshake = f"|protocol|handshake|{plugin}|"
        if not harness.wait_for_new_log(mark, lambda line: handshake in line or first_error((line,))):
            raise RuntimeError(f"missing fresh log event {handshake!r}")
        if error := first_error(fresh_log()):
            raise RuntimeError(error)

        if plugin == "helloworld":
            phase = "waiting for the Hello World webhost to load after handshake"
            ready = harness.wait_for_new_log(
                mark,
                lambda line: line.endswith(("|webhost|loaded", command_ok)) or first_error((line,)),
                timeout=60,
            )
            if error := first_error(fresh_log()):
                raise RuntimeError(error)
            if not ready:
                raise RuntimeError("timed out after 60s without a fresh webhost loaded or command event")
        elif check_close:
            phase = "filling the visible search-and-replace form and activating OK"
            system_command(os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3"),
                           "-I", str(Path(__file__).resolve()),
                           "--fill-and-submit", timeout=60)

        phase = "checking plugin commands and the exact Writer body"
        if check_close:
            phase += " and one plugin close"
        deadline = time.monotonic() + 8
        successful_commands = closes = 0
        while time.monotonic() < deadline:
            observed = doc.getText().getString()
            lines = fresh_log()
            if error := first_error(lines):
                raise RuntimeError(error)
            successful_commands = sum(line.endswith(command_ok) for line in lines)
            if check_close:
                closes = sum(line.partition("|")[2].startswith(close_event) for line in lines)
            if (observed == expected and successful_commands == command_count
                    and (not check_close or closes == 1)):
                break
            time.sleep(0.1)
        else:
            detail = (f"expected {command_count} successful command(s), saw {successful_commands}, "
                      f"and expected Writer body {expected!r}")
            if check_close:
                detail += f" and 1 plugin close, saw {closes}"
            raise RuntimeError(detail)

        result = f"{case} PASS. Writer body = {observed!r}"
        if check_close:
            result += f". Successful commands = {successful_commands}. Plugin closes = {closes}"
        if plugin == "helloworld":
            phase = "checking the Writer body after one document Undo"
            doc.getUndoManager().undo()
            restored = doc.getText().getString()
            if restored != template:
                raise RuntimeError(f"Undo restored {restored!r}, expected {template!r}")
            result += f". Writer body after Undo = {restored!r}"
        elif check_close:
            # The form plugin issues one search-and-replace command per field, so the document
            # must take exactly that many Undo steps and then be back at the seeded template.
            phase = f"checking the Writer body after {successful_commands} document Undo(s)"
            undo = doc.getUndoManager()
            for _ in range(successful_commands):
                if not undo.isUndoPossible():
                    raise RuntimeError(f"Undo disabled before {successful_commands} step(s) were reverted")
                undo.undo()
            restored = doc.getText().getString()
            if restored != template:
                raise RuntimeError(
                    f"{successful_commands} Undo step(s) restored {restored!r}, expected {template!r}")
            result += f". Writer body after Undo = {restored!r}"
        print(result, flush=True)
        return True
    except Exception as error:  # noqa: BLE001 - preserve the first failing step
        print(f"{case} FAIL while {phase}: {error}", file=sys.stderr, flush=True)
        if doc is not None:
            command_error = first_error(fresh_log())
            if command_error and command_error != str(error):
                print(f"First plugin command error: {command_error}", file=sys.stderr, flush=True)
            try:
                observed = doc.getText().getString()
            except Exception:
                pass
        print(f"Writer body = {observed!r}" if observed is not None else "Writer body unavailable",
              file=sys.stderr, flush=True)
        return False
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:
                pass
        if office is not None:
            office.stop()


if __name__ == "__main__":
    if sys.argv[1:] == ["--fill-and-submit"]:
        # Isolated Python omits the script directory; restore only this trusted path.
        sys.path.append(str(Path(__file__).resolve().parent))
        fill_and_submit()
    elif len(sys.argv) == 2 and sys.argv[1] in SAMPLES:
        sys.exit(0 if run(sys.argv[1]) else 1)
    else:
        sys.exit(f"usage: test_upstream_writer.py {{{','.join(SAMPLES)}}}")
