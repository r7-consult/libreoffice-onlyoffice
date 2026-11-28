#!/usr/bin/env python3
"""Ground truth for the ten pilot members, with plain Python-UNO and no plugin host at all.

Why: the pilot tests compare the bridge's result with an expectation. This script runs the same UNO call chains as
docs/UNO_MAPPING.md directly, so the expectations come from LibreOffice itself and not from reading code. If this script
fails, the mapping is wrong, and no bridge change can fix that. Run it first on the Linux host.

    LANG=en_US.UTF-8 soffice --headless --norestore --nologo --nodefault \
        -env:UserInstallation=file:///tmp/ph-oracle --accept="socket,host=localhost,port=2002;urp;" &
    python3 tests/pilot_python_uno.py [--port 2002]

Output: one line per chain, "OK name value", "OBSERVED name value" (no fixed expectation, record it) or "FAIL ...".
Exit code 0 when nothing failed, 1 otherwise. Nothing is saved; the documents are closed.
"""
import argparse
import json
import sys
import time

import uno

PARAGRAPH_BREAK = 0  # com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK
FAILS = []


def report(kind, name, value=None):
    print("%-8s %-34s %s" % (kind, name, json.dumps(value) if value is not None else ""), flush=True)
    if kind == "FAIL":
        FAILS.append(name)


def check(name, actual, expected):
    if actual == expected:
        report("OK", name, actual)
    else:
        report("FAIL", name, {"expected": expected, "actual": actual})


def connect(port):
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    url = "uno:socket,host=localhost,port=%d;urp;StarOffice.ComponentContext" % port
    for _ in range(30):
        try:
            return resolver.resolve(url)
        except Exception:
            time.sleep(1)
    sys.exit("no LibreOffice on port %d" % port)


def calc_chains(desktop):
    doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
    try:
        # Api.GetActiveSheet(): root XModel.getCurrentController, then XSpreadsheetView.getActiveSheet
        sheet = doc.getCurrentController().getActiveSheet()
        first = doc.getSheets().getByIndex(0)
        check("GetActiveSheet is sheet 0", sheet.getName(), first.getName())  # ApiWorksheet.GetName(): XNamed.getName
        # ApiWorksheet.GetRange(addr): XCellRange.getCellRangeByName
        rng = sheet.getCellRangeByName("A1:B2")
        a = rng.getRangeAddress()
        check("GetRange A1:B2 address", [a.StartColumn, a.StartRow, a.EndColumn, a.EndRow], [0, 0, 1, 1])
        # ApiRange.SetValue then GetValue: setDataArray / getDataArray, numbers
        rng.setDataArray(((1.0, 2.0), (3.0, 4.5)))
        check("GetValue after SetValue numbers", [list(r) for r in rng.getDataArray()], [[1.0, 2.0], [3.0, 4.5]])
        # elements of type any: strings and numbers mixed (why the bridge must support `any`)
        rng.setDataArray((("a", 5.0), (6.0, "b")))
        check("GetValue mixed any", [list(r) for r in rng.getDataArray()], [["a", 5.0], [6.0, "b"]])
        # one cell
        one = sheet.getCellRangeByName("D4")
        one.setDataArray(((7.0,),))
        check("GetValue single cell", [list(r) for r in one.getDataArray()], [[7.0]])
        # empty cells come back as empty strings
        check("GetValue empty cell", [list(r) for r in sheet.getCellRangeByName("F9").getDataArray()], [[""]])
        # a scalar SetValue fills the range: setDataArray with the scalar repeated to the range size
        sq = sheet.getCellRangeByName("C3:D4")
        sq.setDataArray(((7.0, 7.0), (7.0, 7.0)))
        check("SetValue scalar over C3:D4", [list(r) for r in sq.getDataArray()], [[7.0, 7.0], [7.0, 7.0]])
        # size cap: the address of a huge range is read without touching its data
        big = sheet.getCellRangeByName("A1:XFD1048576").getRangeAddress()
        check("huge range cell count",
              (big.EndColumn - big.StartColumn + 1) * (big.EndRow - big.StartRow + 1) > 1000000, True)
        # one Undo step: a single setDataArray is undone by one undo()
        um = doc.getUndoManager()
        before = [list(r) for r in rng.getDataArray()]
        rng.setDataArray(((9.0, 9.0), (9.0, 9.0)))
        um.undo()
        check("setDataArray is one undo step", [list(r) for r in rng.getDataArray()], before)
    finally:
        doc.close(True)


def writer_chains(desktop):
    doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
    try:
        # root XTextDocument.getText
        text = doc.getText()
        cur = text.createTextCursor()
        text.insertString(cur, "first", False)
        text.insertControlCharacter(cur, PARAGRAPH_BREAK, False)
        text.insertString(cur, "second", False)
        # ApiDocument.GetElementsCount / GetElement(i): XEnumerationAccess.createEnumeration + loop
        paragraphs = []
        en = text.createEnumeration()
        while en.hasMoreElements():
            paragraphs.append(en.nextElement())
        check("GetElementsCount", len(paragraphs), 2)
        # ApiParagraph.GetText(): XTextRange.getString
        check("GetElement(1).GetText", paragraphs[1].getString(), "second")
        # ApiParagraph.AddText(t) appends at the END of the paragraph (ONLYOFFICE): XTextRange.getEnd (read),
        # XSimpleText.createTextCursorByRange(end), then insertString(cursor, t, false).
        c2 = text.createTextCursorByRange(paragraphs[1].getEnd())
        text.insertString(c2, "!", False)
        after = []
        en = text.createEnumeration()
        while en.hasMoreElements():
            after.append(en.nextElement().getString())
        check("paragraphs after AddText('!')", after, ["first", "second!"])
        check("paragraph count after AddText", len(after), 2)
    finally:
        doc.close(True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=2002)
    args = ap.parse_args()
    ctx = connect(args.port)
    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    calc_chains(desktop)
    writer_chains(desktop)
    print("pilot_python_uno: %d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
