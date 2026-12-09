"""Physical Calc and Writer gates for the unmodified upstream Serbian Text Converter plugin.

The pinned `serbian-text-converter` package (sdkjs-plugins content) is the one real marketplace
plugin present in the pinned content folder that reaches `ApiRange.GetFormula` on a spreadsheet
(docs/API_USAGE.csv also lists `ai`, but that plugin is not in the pinned content set and read
only for reference), so this gate runs the plugin exactly as a user would: select a rectangle in
Calc, then click the panel's primary button with a real AT-SPI/xdotool click.

    ForEach -> GetFormula -> GetValue -> SetValue

The fixture is a mixed rectangle:
  - B2 is TEXT Cyrillic, the only convertible cell.
  - C2 is FORMULA `="<same Cyrillic>"`: it must stay a formula, untouched.
  - D2 is VALUE 42 and E2 a text sentinel, both outside the selection.

Assertions are on the document, never on an API reply: one command Undo restores B2 and keeps
C2 a formula, and Redo reconverts B2 while C2 stays a formula. Loading the page or a successful
`executeMethod` reply is not proof.

Run with --writer to select a leading or trailing paragraph mark alongside Жена.
The plugin preserves a leading empty split entry and drops one trailing empty entry.
Both physical conversions must keep the neighbors and paragraph breaks through Undo/Redo.

Set PLUGINHOST_PLUGINS_DIR to the pinned marketplace content and
PLUGINHOST_PLUGIN=serbian-text-converter.
"""
import os
from pathlib import Path
import subprocess
import sys
import time

PLUGIN = "serbian-text-converter"
BUTTON = "Convert to Latin"
# AT-SPI shape measured on LO 25.8.7.3 (see docs/RESULTS.md): the undocked panel is its own
# top-level `frame` named "Plugin Host"; inside it the plugin's WebKit document is a
# `document web` named from config.json ("Serbian text converter"); the primary button's
# accessible name is the label the plugin writes into #btnPrimary.
FRAME_NAME = "Plugin Host"
WEB_DOC_NAME = "serbian text converter"
CYRILLIC = "\u0416\u0435\u043d\u0430"           # Zhena
LATIN = "\u017dena"                             # Zena
FORMULA = '="' + CYRILLIC + '"'
NUMBER = 42
SENTINEL = "sentinel-e2"


def _find_button():
    """The enabled primary button inside the plugin's own floating panel.

    The match is anchored on the whole ancestor path, not on a substring of the button label:
    a bare "contains latin" match also accepts any LibreOffice or other plugin web button whose
    text happens to contain that word, which would click the wrong control and still look green.
    """
    import pyatspi as at
    from gi.repository import GLib

    def walk(node, depth=0, path=()):
        try:
            role = node.getRoleName()
            name = (node.name or "").strip()
            here = path + ((role, name),)
            if role == "push button" and name == BUTTON:
                roles = [r for r, _ in here]
                names = [n for _, n in here]
                state = node.getState()
                in_plugin_web = web_doc_ok(roles, names)
                in_plugin_frame = plugin_frame_ok(names)
                if (in_plugin_web and in_plugin_frame and state.contains(at.STATE_SENSITIVE)
                        and state.contains(at.STATE_VISIBLE) and state.contains(at.STATE_SHOWING)):
                    return node, here
            if depth < 16:
                for index in range(min(node.childCount, 120)):
                    found = walk(node[index], depth + 1, here)
                    if found is not None:
                        return found
        except (GLib.Error, IndexError, NotImplementedError):
            pass
        return None

    def web_doc_ok(roles, names):
        # The nearest enclosing `document web` must be this plugin's own document.
        web = [(r, n) for r, n in zip(roles, names) if r == "document web"]
        return bool(web) and web[-1][1].strip().lower() == WEB_DOC_NAME

    def plugin_frame_ok(names):
        return any(n == FRAME_NAME for n in names)

    return walk(at.Registry.getDesktop(0))


def physical_click(timeout=40):
    """Waits for the enabled "Convert to Latin" button and clicks it with the real pointer.

    Prints "CLICKED <ancestor path> EXTENTS ..." so the evidence names the exact control that was
    hit; a click on the wrong control is visible instead of being inferred after the fact.
    """
    import pyatspi as at

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        found = _find_button()
        if found is not None:
            button, here = found
            x, y, width, height = button.queryComponent().getExtents(at.DESKTOP_COORDS)
            if min(x, y) >= 0 and min(width, height) > 0:
                path = " > ".join(f"{r}:{n!r}" for r, n in here)
                print(f"CLICKED {path} EXTENTS {x},{y} {width}x{height}", flush=True)
                subprocess.run(["xdotool", "mousemove", str(x + width // 2),
                                str(y + height // 2), "click", "1"], check=True, timeout=5)
                return 0
        time.sleep(0.2)
    print("NOT FOUND", flush=True)
    return 1


def _snapshot(sheet, address):
    cell = sheet.getCellRangeByName(address)
    return {
        "type": cell.getType().value,
        "formula": cell.getFormula(),
        "string": cell.getString(),
    }


def _open_and_click(office, frame):
    import harness
    from test_stage15 import system_command

    mark = harness.log_mark()
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    assert harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=40), (
            f"No fresh {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}")
    atspi_python = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
    result = system_command(
        atspi_python, "-I", str(Path(__file__).resolve()), "--physical-click", timeout=90).strip()
    assert result.startswith("CLICKED "), f"Panel did not expose a clickable {BUTTON!r}: {result!r}"
    assert "document web:'Serbian text converter'" in result, result
    assert f"frame:'{FRAME_NAME}'" in result, result
    assert f"push button:'{BUTTON}'" in result, result
    print(f"Clicked: {result}", flush=True)
    return mark


def _writer_case(office, leading_mark):
    import harness
    from test_upstream_datepicker import open_document_via_ipc

    doc = open_document_via_ipc(harness, office, "writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        text = doc.getText()
        before = ["KEEP", CYRILLIC, "AFTER"]
        expected = ["KEEP", LATIN, "AFTER"]
        text.setString(before[0])
        tail = text.createTextCursorByRange(text.getEnd())
        for value in before[1:]:
            text.insertControlCharacter(tail, 0, False)  # PARAGRAPH_BREAK
            text.insertString(tail, value, False)

        def paragraphs():
            return [para.getString() for para in text.createEnumeration()]

        assert paragraphs() == before, f"Unexpected Writer seed: {paragraphs()!r}"
        left, word, right = text.createEnumeration()
        if leading_mark:
            start, end = left.getEnd(), word.getEnd()
            selected = "\n" + CYRILLIC
        else:
            start, end = word.getStart(), right.getStart()
            selected = CYRILLIC + "\n"
        cursor = text.createTextCursorByRange(start)
        cursor.gotoRange(end, True)
        assert controller.select(cursor), "Writer did not select the seeded range"
        view = controller.getViewCursor()
        assert view.getString() == selected, f"Unexpected Writer selection: {view.getString()!r}"
        undo = doc.getUndoManager()
        undo.clear()
        _open_and_click(office, frame)

        deadline = time.monotonic() + 40
        after = paragraphs()
        while time.monotonic() < deadline and after == before:
            time.sleep(0.2)
            after = paragraphs()
        assert after == expected, f"For selection {selected!r}, got {after!r}, expected {expected!r}"
        titles = undo.getAllUndoActionTitles()
        assert len(titles) == 1, f"Expected one Writer Undo action, got {titles!r}"
        undo.undo()
        restored = paragraphs()
        assert restored == before, f"Undo restored {restored!r}, expected {before!r}"
        undo.redo()
        redone = paragraphs()
        assert redone == expected, f"Redo restored {redone!r}, expected {expected!r}"
        print(f"Writer selection {selected!r}: {after!r}, Undo {restored!r}, Redo {redone!r}", flush=True)
    finally:
        doc.setModified(False)
        doc.close(True)


def run(writer=False):
    import harness

    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run this gate without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for handshake assertions"
    if writer:
        with harness.checked_office(timeout=60) as office:
            _writer_case(office, leading_mark=True)
            _writer_case(office, leading_mark=False)
        print("PASS unmodified Serbian Text Converter in Writer with one Undo/Redo per selection",
              flush=True)
        return 0

    from test_upstream_datepicker import open_calc_via_ipc

    with harness.checked_office(timeout=60) as office:
        doc = open_calc_via_ipc(harness, office)
        try:
            sheet = harness.sheet(doc)
            controller = doc.getCurrentController()
            frame = controller.getFrame()
            frame.activate()
            sheet.getCellRangeByName("B2").setString(CYRILLIC)
            sheet.getCellRangeByName("C2").setFormula(FORMULA)
            sheet.getCellRangeByName("D2").setValue(NUMBER)
            sheet.getCellRangeByName("E2").setString(SENTINEL)
            assert controller.select(sheet.getCellRangeByName("B2:C2")), "Calc did not select B2:C2"
            undo = doc.getUndoManager()
            undo.clear()  # drop the seeding edits so only the plugin command is undoable
            assert undo.getAllUndoActionTitles() == (), undo.getAllUndoActionTitles()
            before = {address: _snapshot(sheet, address)
                      for address in ("B2", "C2", "D2", "E2")}

            mark = _open_and_click(office, frame)

            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                if sheet.getCellRangeByName("B2").getString() == LATIN:
                    break
                time.sleep(0.2)

            after = {address: _snapshot(sheet, address)
                     for address in ("B2", "C2", "D2", "E2")}
            assert after != before, f"the click changed nothing: {after!r}"
            assert after["B2"] == {"type": "TEXT", "formula": LATIN, "string": LATIN}, after
            assert after["C2"] == {"type": "FORMULA", "formula": FORMULA, "string": CYRILLIC}, (
                f"Formula cell C2 was flattened or rewritten: {after['C2']!r}")
            assert after["D2"]["formula"] == str(NUMBER), after
            assert after["E2"]["string"] == SENTINEL, after

            commands = [line for line in harness.read_log_lines()[mark:]
                        if f"|command|ok|{PLUGIN}" in line]
            assert commands, (
                f"No successful command for {PLUGIN}: {harness.read_log_lines()[mark:][-12:]!r}")
            titles = list(undo.getAllUndoActionTitles())
            assert len(titles) == 1, f"Expected one Undo action, got {titles!r}"
            print(f"Converted: {after['B2']!r}; formula kept: {after['C2']!r}", flush=True)

            undo.undo()
            restored = {address: _snapshot(sheet, address)
                        for address in ("B2", "C2", "D2", "E2")}
            assert restored == before, (
                f"one Undo did not restore the exact before state: {restored!r} != {before!r}")

            undo.redo()
            redone = {address: _snapshot(sheet, address)
                      for address in ("B2", "C2", "D2", "E2")}
            assert redone == after, (
                f"Redo did not restore the exact after state: {redone!r} != {after!r}")
        finally:
            doc.setModified(False)
            doc.close(True)
    print(f"PASS unmodified Serbian Text Converter {CYRILLIC!r} -> {LATIN!r} in Calc "
          f"with one Undo/Redo and C2 still {FORMULA!r}", flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--physical-click"]:
        sys.exit(physical_click())
    elif args == ["--writer"]:
        sys.exit(run(writer=True))
    elif not args:
        sys.exit(run())
    else:
        sys.exit(f"Unexpected arguments: {args}")
