#!/usr/bin/env python3
"""Create a matched input pair and inspect saved Chinese Formatter results."""

import argparse
from decimal import Decimal, InvalidOperation
import filecmp
from pathlib import Path
import posixpath
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"s": MAIN}
ADDRESSES = ("B3", "C3", "D3")
FORMATTED = ("你好，世界！", "中文？")
SOURCES = {"changed": ("你好,世界!", "中文?"), "no-change": FORMATTED}


def create_xlsx(path, texts):
    with ZipFile(path, "x") as book:
        book.writestr("[Content_Types].xml", """
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Override PartName="/xl/workbook.xml"
    ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml"
    ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>""")
        book.writestr("_rels/.rels", f"""
<Relationships xmlns="{PACKAGE_REL}">
  <Relationship Id="rId1" Type="{OFFICE_REL}/officeDocument" Target="xl/workbook.xml"/>
</Relationships>""")
        book.writestr("xl/workbook.xml", f"""
<workbook xmlns="{MAIN}" xmlns:r="{OFFICE_REL}">
  <sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>
</workbook>""")
        book.writestr("xl/_rels/workbook.xml.rels", f"""
<Relationships xmlns="{PACKAGE_REL}">
  <Relationship Id="rId1" Type="{OFFICE_REL}/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>""")
        book.writestr("xl/worksheets/sheet1.xml", f"""
<worksheet xmlns="{MAIN}">
  <dimension ref="B3:D3"/>
  <sheetData><row r="3">
    <c r="B3" t="inlineStr"><is><t>{texts[0]}</t></is></c>
    <c r="C3" t="inlineStr"><is><t>{texts[1]}</t></is></c>
    <c r="D3"><f>13+29</f><v>42</v></c>
  </row></sheetData>
</worksheet>""")


def part_path(parent, target):
    return posixpath.normpath(posixpath.join(parent, target)).lstrip("/")


def text_runs(element):
    if element is None:
        raise ValueError("Missing string content")
    return "".join(run.text or "" for run in element.findall("s:t", NS)
                   + element.findall("s:r/s:t", NS))


def read_text(cell, strings):
    cell_type = cell.get("t")
    if cell.find("s:f", NS) is None:
        if cell_type == "inlineStr":
            return text_runs(cell.find("s:is", NS))
        if cell_type == "s":
            index = int(cell.findtext("s:v", "", NS))
            if 0 <= index < len(strings):
                return text_runs(strings[index])
    raise ValueError(f"{cell.get('r')} must contain literal text")


def is_42(value):
    try:
        return Decimal(value) == 42
    except InvalidOperation:
        return False


def snapshot(path, expected_text, *, source=False):
    with ZipFile(path) as book:
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        sheets = workbook.findall("s:sheets/s:sheet", NS)
        if len(sheets) != 1 or sheets[0].get("name") != "Sheet1":
            raise ValueError("Expected exactly one worksheet named Sheet1")
        rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        sheet_id = sheets[0].get(f"{{{OFFICE_REL}}}id")
        targets = {rel.get("Id"): rel.attrib["Target"] for rel in rels
                   if rel.get("Type") == f"{OFFICE_REL}/worksheet"}
        worksheet = ET.fromstring(book.read(part_path("xl", targets[sheet_id])))
        strings = []
        for rel in rels:
            if rel.get("Type") == f"{OFFICE_REL}/sharedStrings":
                table = ET.fromstring(book.read(part_path("xl", rel.attrib["Target"])))
                strings = table.findall("s:si", NS)
                break

    cells = {}
    for cell in worksheet.findall("s:sheetData/s:row/s:c", NS):
        address = cell.get("r")
        if address in ADDRESSES:
            if address in cells:
                raise ValueError(f"Duplicate cell {address}")
            cells[address] = cell
    missing = [address for address in ADDRESSES if address not in cells]
    if missing:
        raise ValueError(f"Missing cells: {', '.join(missing)}")
    texts = tuple(read_text(cells[address], strings) for address in ("B3", "C3"))
    if texts != expected_text:
        raise ValueError(f"B3:C3 expected {expected_text!r}, found {texts!r}")

    cell = cells["D3"]
    formula = cell.find("s:f", NS)
    cache = cell.findtext("s:v", "", NS).strip()
    if formula is not None:
        if (formula.text != "13+29" or cell.get("t", "n") != "n"
                or ((source or cache) and not is_42(cache))):
            raise ValueError(f"D3 has unexpected formula or cache: {formula.text!r}, {cache!r}")
        return f"B3:C3 {texts!r}, D3 FORMULA =13+29 (cache {cache or 'absent'})"
    if not source and cell.get("t", "n") == "n" and is_42(cache):
        return f"B3:C3 {texts!r}, D3 VALUE 42"
    raise ValueError("D3 must contain =13+29" + (" with cache 42" if source else " or numeric 42"))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Open each source in ONLYOFFICE, select B3:D3, use Force Full-width, "
               "then use Save As to create a fresh XLSX. The byte comparison rejects "
               "pristine copies. To confirm the plugin action, observe it in the editor.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="write changed.xlsx and no-change.xlsx")
    create.add_argument("directory", type=Path)
    verify = commands.add_parser("verify", help="check the source baseline and a saved result")
    verify.add_argument("case", choices=SOURCES)
    verify.add_argument("source", type=Path)
    verify.add_argument("saved", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "create":
            args.directory.mkdir(parents=True, exist_ok=True)
            for case, texts in SOURCES.items():
                path = args.directory / f"{case}.xlsx"
                create_xlsx(path, texts)
                print(f"{path}: {snapshot(path, texts, source=True)}")
        else:
            if args.source.samefile(args.saved):
                raise ValueError("Supply the saved XLSX separately from the source")
            if filecmp.cmp(args.source, args.saved, shallow=False):
                raise ValueError("Saved XLSX is byte-identical to the source. "
                                 "Use Save As in ONLYOFFICE to create a fresh result.")
            source = snapshot(args.source, SOURCES[args.case], source=True)
            saved = snapshot(args.saved, FORMATTED)
            print(f"Source ({args.case}): {source}")
            print(f"Saved ({args.case}): {saved}")
    except (OSError, ValueError, BadZipFile, ET.ParseError, KeyError) as error:
        parser.exit(1, f"Could not validate fixture: {error}\n")


if __name__ == "__main__":
    main()
