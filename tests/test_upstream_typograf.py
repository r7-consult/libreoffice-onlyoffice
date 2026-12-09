"""Physical Writer gate for the unmodified upstream Typograf plugin.

Typograf is the smallest real plugin that exercises the *whole* text-plugin
decision chain:

    Correct text -> GetSelectedText -> GetVersion -> (string?) ->
        GetSelectionType -> "text"? -> Api.ReplaceTextSmart -> PasteText

Loading the page, or a successful executeMethod reply, is not proof. The
assertions are the Writer paragraph after the physical "Correct text" click and
one Undo that restores the original text.

Set PLUGINHOST_PLUGINS_DIR to the pinned marketplace content and
PLUGINHOST_PLUGIN=typograf.
"""
import os
import subprocess
import sys
import time

PLUGIN = "typograf"
ORIGINAL = 'Hello "world"'
# Typograf's default locale is en-GB, whose quotes rule gives ‘…’.
CONVERTED = "Hello ‘world’"
BUTTON = "Correct text"


def _find_button(name):
    import pyatspi as at
    from gi.repository import GLib

    found = []

    def walk(node, depth=0, in_web=False):
        try:
            role = node.getRoleName()
            in_web = in_web or role == "document web"
            if in_web and role == "push button" and node.name == name:
                state = node.getState()
                if state.contains(at.STATE_VISIBLE) and state.contains(at.STATE_SHOWING):
                    found.append(node)
                    return
            if depth < 16 and role not in ("table", "document spreadsheet", "spreadsheet", "table cell"):
                for index in range(min(node.childCount, 120)):
                    walk(node[index], depth + 1, in_web)
                    if found:
                        return
        except (GLib.Error, IndexError, NotImplementedError):
            pass

    walk(at.Registry.getDesktop(0))
    return found


def physical_click(name, timeout=30):
    import pyatspi as at

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        buttons = _find_button(name)
        if buttons:
            x, y, width, height = buttons[0].queryComponent().getExtents(at.DESKTOP_COORDS)
            if min(x, y) >= 0 and min(width, height) > 0:
                subprocess.run(["xdotool", "mousemove", str(x + width // 2),
                                str(y + height // 2), "click", "1"], check=True, timeout=5)
                return "CLICKED"
        time.sleep(0.15)
    return "NOT FOUND"


def run():
    import harness
    from pathlib import Path
    from test_stage15 import system_command

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for handshake assertions"
    atspi_python = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
    with harness.checked_office(timeout=45) as office:
        doc = office.new_document("writer")
        try:
            controller = doc.getCurrentController()
            frame = controller.getFrame()
            frame.activate()
            doc.getText().setString(ORIGINAL)
            cursor = doc.getText().createTextCursor()
            cursor.gotoStart(False)
            cursor.gotoEnd(True)
            assert controller.select(cursor), "Writer did not select the paragraph"
            undo = doc.getUndoManager()
            undo.clear()
            mark = harness.log_mark()
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            assert harness.wait_for_new_log(
                mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30), (
                    f"No fresh {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}")

            # The office Python has no pyatspi; the AT-SPI click runs in the
            # system interpreter against the same private X display.
            result = system_command(
                atspi_python, "-I", str(Path(__file__).resolve()),
                "--physical-click", BUTTON, timeout=60).strip()
            assert result == "CLICKED", f"Typograf did not expose a clickable {BUTTON!r}: {result!r}"

            deadline = time.monotonic() + 30
            text = ""
            while time.monotonic() < deadline:
                text = doc.getText().getString()
                if text == CONVERTED:
                    break
                time.sleep(0.25)
            assert text == CONVERTED, (
                f"Typograf wrote {text!r}, expected {CONVERTED!r}; "
                f"recent log: {harness.read_log_lines()[mark:][-12:]!r}")

            titles = list(undo.getAllUndoActionTitles())
            assert len(titles) == 1, f"Expected one Undo action, got {titles!r}"
            undo.undo()
            assert doc.getText().getString() == ORIGINAL, (
                f"Undo did not restore {ORIGINAL!r}: {doc.getText().getString()!r}")
        finally:
            doc.setModified(False)
            doc.close(True)
    print(f"PASS unmodified Typograf {ORIGINAL!r} -> {CONVERTED!r} in Writer with one Undo",
          flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--physical-click":
        print(physical_click(args[1]), flush=True)
    elif not args:
        sys.exit(run())
    else:
        sys.exit(f"Unexpected arguments: {args}")
