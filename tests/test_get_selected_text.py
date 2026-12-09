"""Gate: executeMethod("GetSelectedText", [props]) reads the live Calc selection.

Upstream translation, typography and converter plugins (typograf, deepL, apertium, bergamot,
thesaurus, grammalecte, languagetool, ...) call executeMethod("GetSelectedText", [props]) on a
spreadsheet session and split the reply on the requested TableCellSeparator/TableRowSeparator.
The host used to route GetSelectedText only to a Writer view cursor, so Calc threw "active
document is not a text document" and the plugins did nothing. This gate proves the Calc branch
reads the selection, honours the separators on a real multi-cell range, keeps a single cell
verbatim (a tab or newline inside it is not a cell/row break), returns "" for an empty
selection like ONLYOFFICE, and that the Writer path is unchanged.

Each document selects a different range; the fixture reports three replies into A1/A2/A3:
  * sep=<json>  requested TableCellSeparator "\\n"
  * def=<json>  SDK defaults ("\\t" cell, "\\r\\n" row)
  * pipe=<json> both separators "|"
Multi-cell: the three replies are the display text of each selected cell joined by the requested
separators. Single cell: all three replies are the cell's text byte-for-byte. Empty: all three
are "".
Writer: select a known paragraph, then dispatch Read selection to replace it with "sel=<text>".
The default opens documents through same-profile soffice IPC. Use --open=uno for the remote-open reproducer.
Use --case to isolate one case; this is a diagnostic, not the seven-document gate.
"""
import argparse
from functools import partial
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "get-selected-text"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
WRITER_TEXT = "Hello selected text 456"


def _phase(message):
    print(f"get_selected_text t={time.monotonic():.3f} {message}", file=sys.stderr, flush=True)


def _open_deck_and_wait(office, frame, mark):
    # `mark` must predate the document that owns the session: the panel can handshake while
    # loadComponentFromURL is still running, before the deck request. A later mark would then
    # miss the handshake.
    _phase(f"deck request mark={mark}")
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    _phase("deck request returned; waiting for handshake")
    hits = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
    _phase("handshake observed" if hits else "handshake not observed")
    assert hits, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"
    # Registration follows handler installation in the page; a host handshake alone does not.
    ready = f"|protocol|contextMenu|{PLUGIN}|items=1"
    assert harness.wait_for_new_log(mark, lambda line: ready in line, timeout=30), "no Read selection registration"
    mark = harness.log_mark()
    harness.dispatch(office, frame, f"vnd.pluginhost:{PLUGIN}:read-selection")
    cmd = harness.wait_for_new_log(
        mark,
        lambda line: line.split("|")[1:4] in (
            ["command", "ok", PLUGIN], ["command", "error", PLUGIN], ["command", "timeout", PLUGIN],
        ),
        timeout=30,
    )
    _phase(f"command observed: {cmd[0].split('|')[2]}" if cmd else "command not observed")
    # One report command follows the selection read(s).
    assert cmd and cmd[0].split("|")[1:4] == ["command", "ok", PLUGIN], \
        f"Fixture command failed: {cmd!r}; recent {harness.read_log_lines()[mark:][-10:]!r}"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _format_key(doc, code):
    from com.sun.star.lang import Locale

    formats = doc.getNumberFormats()
    locale = Locale("en", "US", "")
    key = formats.queryKey(code, locale, True)
    return key if key != -1 else formats.addNew(code, locale)


def _replies(office, address, seed):
    """Open the deck on a fresh Calc document and return the fixture's A1/A2/A3 replies."""
    mark = harness.log_mark()
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        seed(doc, sheet)
        controller = doc.getCurrentController()
        assert controller.select(sheet.getCellRangeByName(address)), f"could not select {address}"
        _phase(f"{address}: selected {controller.getSelection().getRangeAddress()} "
               f"doc={doc.getURL() or 'untitled'} uid={getattr(doc, 'RuntimeUID', '?')}")
        frame = controller.getFrame()
        frame.activate()
        _open_deck_and_wait(office, frame, mark)
        report = {
            "A1": harness.wait_cell(doc, "A1", "sep="),
            "A2": harness.wait_cell(doc, "A2", "def="),
            "A3": harness.wait_cell(doc, "A3", "pipe="),
        }
        _phase(f"{address}: replies {report}")
        return report
    finally:
        _close(doc)


def _assert_replies(report, sep, default, pipe, label):
    expected = {
        "A1": "sep=" + json.dumps(sep),
        "A2": "def=" + json.dumps(default),
        "A3": "pipe=" + json.dumps(pipe),
    }
    if report != expected:
        raise RuntimeError(
            f"{label} GetSelectedText failed: {json.dumps(report, indent=2)}; expected {expected!r}")


def _calc_multicell(office):
    """Four selected cells: text, 0.00 number, 0.0% number and a formula.

    ONLYOFFICE returns each cell's displayed text, so the assertion would fail for raw values.
    """

    def seed(doc, sheet):
        sheet.getCellRangeByName("B3").setString("cell-a")
        sheet.getCellRangeByName("C3").setValue(42)
        sheet.getCellRangeByName("C3").NumberFormat = _format_key(doc, "0.00")
        sheet.getCellRangeByName("D3").setValue(0.375)
        sheet.getCellRangeByName("D3").NumberFormat = _format_key(doc, "0.0%")
        sheet.getCellRangeByName("E3").setFormula("=1+2")

    display = ["cell-a", "42.00", "37.5%", "3"]
    report = _replies(office, "B3:E3", seed)
    _assert_replies(report, "\n".join(display), "\t".join(display),
                    "|".join(display), "multi-cell")
    return report


def _calc_single_cell(office, value, address, label):
    def seed(doc, sheet):
        sheet.getCellRangeByName(address).setString(value)

    report = _replies(office, address, seed)
    _assert_replies(report, value, value, value, label)
    return report


def _calc_empty(office):
    report = _replies(office, "C3", lambda doc, sheet: None)
    _assert_replies(report, "", "", "", "empty-selection")
    return report


def _writer_pass(office):
    mark = harness.log_mark()
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        doc.getText().setString(WRITER_TEXT)
        cursor = doc.getText().createTextCursor()
        cursor.gotoStart(False)
        cursor.gotoEnd(True)
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select the paragraph")
        _open_deck_and_wait(office, frame, mark)

        deadline = time.time() + 30
        report = ""
        while time.time() < deadline:
            report = doc.getText().getString()
            if report.startswith("sel="):
                break
            time.sleep(0.5)
    finally:
        _close(doc)
    expected = "sel=" + WRITER_TEXT
    if report != expected:
        raise RuntimeError(f"Writer GetSelectedText failed: {report!r}, expected {expected!r}")
    return report


def _writer_partial_word_pass(office):
    """A word-level selection must read back verbatim: no phantom separator, no truncation."""
    mark = harness.log_mark()
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        doc.getText().setString(WRITER_TEXT)
        paragraph = doc.getText().createEnumeration().nextElement()
        cursor = doc.getText().createTextCursorByRange(paragraph.getStart())
        cursor.goRight(6, False)   # past "Hello "
        cursor.goRight(8, True)    # "selected"
        if not controller.select(cursor):
            raise RuntimeError("Writer did not select the partial word")
        _open_deck_and_wait(office, frame, mark)
        deadline = time.time() + 30
        report = ""
        while time.time() < deadline:
            report = doc.getText().getString()
            if "sel=" in report:
                break
            time.sleep(0.5)
    finally:
        _close(doc)
    # The fixture replaces the live selection in place, so the surrounding text survives: the reply
    # is spliced into "Hello " + reply + " text 456". A truncating or separator-polluting reader
    # shows up here.
    expected = "Hello sel=selected text 456"
    if report != expected:
        raise RuntimeError(f"Writer partial GetSelectedText failed: {report!r}, expected {expected!r}")
    return report


def _writer_para_mark_pass(office):
    """A selection of exactly one paragraph mark (P.end..Q.start) must return the separator.

    writerSelectionText used to clamp the P.end..Q.start intersection and drop it, so a selection
    that was exactly the paragraph break read back as "" and the plugin lost the boundary.
    The fixture passes NO properties to GetSelectedText (tests/plugins/get-selected-text/code.js),
    so the reply is the SDK DEFAULT "\n" and not the "\r" an earlier draft of this docstring
    claimed. The fixture seeds "P", a paragraph break, "Q", selects P.end..Q.start, and inserts
    "sel=<reply>" as a new paragraph at the selection; a correct "\n" reply leaves "Psel=\nQ", a
    dropped one "Psel=Q".
    """
    mark = harness.log_mark()
    doc = office.new_document("writer")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        text = doc.getText()
        text.setString("P")
        tail = text.createTextCursorByRange(text.getEnd())
        text.insertControlCharacter(tail, 0, False)  # PARAGRAPH_BREAK
        text.insertString(tail, "Q", False)

        paragraphs = list(text.createEnumeration())
        mark_cursor = text.createTextCursorByRange(paragraphs[0].getEnd())
        mark_cursor.gotoRange(paragraphs[1].getStart(), True)
        if mark_cursor.getString() != "\n":
            raise RuntimeError(f"seed is not a bare paragraph mark: {mark_cursor.getString()!r}")
        if not controller.select(mark_cursor):
            raise RuntimeError("Writer did not select the paragraph mark")
        _open_deck_and_wait(office, frame, mark)
        deadline = time.time() + 30
        report = ""
        while time.time() < deadline:
            report = text.getString()
            if "sel=" in report:
                break
            time.sleep(0.5)
    finally:
        _close(doc)
    expected = "Psel=\nQ"
    if report != expected:
        raise RuntimeError(f"Writer paragraph-mark GetSelectedText failed: {report!r}, "
                           f"expected {expected!r} (selected paragraph mark was dropped)")
    return report


CASES = {
    "multicell": _calc_multicell,
    "single_cell_tab": partial(_calc_single_cell, value="a\tb", address="D10", label="single-cell-tab"),
    "single_cell_newline": partial(_calc_single_cell, value="a\nb", address="D11", label="single-cell-newline"),
    "empty": _calc_empty,
    "writer": _writer_pass,
    "writer_partial_word": _writer_partial_word_pass,
    "writer_para_mark": _writer_para_mark_pass,
}


def run(open_mode="ipc", case=None):
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        opener = office.new_document
        if open_mode == "ipc":
            from test_upstream_datepicker import open_document_via_ipc

            opener = partial(open_document_via_ipc, harness, office)

        def open_document(kind):
            _phase(f"document open begin mode={open_mode} kind={kind}")
            doc = opener(kind)
            _phase(f"document open end mode={open_mode} kind={kind}")
            return doc

        office.new_document = open_document
        results = {}
        for name in CASES if case is None else (case,):
            _phase(f"case={name}")
            results[name] = CASES[name](office)
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the seven-case GetSelectedText gate or a single diagnostic.")
    parser.add_argument("--open", choices=("uno", "ipc"), default="ipc",
                        help="How to open each document (default: ipc)")
    parser.add_argument("--case", choices=CASES, help="Run only this case (diagnostic; default: run all seven)")
    args = parser.parse_args()
    label = f"get_selected_text diagnostic ({args.case})" if args.case else "get_selected_text"
    try:
        run(args.open, args.case)
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"{label}: FAIL: {err}")
    print(f"{label}: PASS")
