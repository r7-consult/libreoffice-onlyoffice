"""Gate: Calc `ApiRange.GetFormula` preserves a formula cell through a converter-style rewrite.

Pinned plugin: Serbian Text Converter
(`sdkjs-plugins/content/serbian-text-converter/code.js:275-378`). Its cell path reads
`cell.GetFormula()` and `cell.GetValue()` for every selected cell, treats a value whose formula
starts with `=` as not convertible, then `SetValue`s the planned updates. The shim implements
`GetValue` but not `GetFormula`; the plugin catches the resulting TypeError and substitutes `""`,
so a formula cell is misclassified as literal text and `SetValue` flattens it.

This gate uses a fixture that mirrors that path exactly (no upstream source is modified):
  - B2 is TEXT "Zhena" (Cyrillic) and must be converted to Latin "Zena".
  - C2 is FORMULA `="Zhena"` displaying the same Cyrillic text; it must stay a formula.
  - D2 is a numeric VALUE 42 and must not be touched.
  - E2 is an unselected sentinel and must not be touched.
The gate is non-vacuous: B2 must become the Latin text before C2 is judged, so a fixture/init
failure cannot masquerade as the expected red control. On the pre-slice artifact C2 flattens to
TEXT and copies B2's converted value.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-formula-read"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
MARKER = "PASSED"
TEXT_SEED = "\u0416\u0435\u043d\u0430"          # Zhena (Cyrillic)
FORMULA_SEED = '="\u0416\u0435\u043d\u0430"'      # ="Zhena"
CONVERTED = "\u017dena"                        # Zena (Latin)
UNSELECTED = "sentinel-e2"

# GetFormula contract seeds (column T) and the exact strings the host must produce in Z1.
# Upstream `GetFormula` on one cell = "="+formula for a formula (matrix normalised to its
# "=..." body) else the raw value WITHOUT number formatting and WITHOUT apostrophe escaping.
CONTRACT_SEEDS = {
    "T1": ("string", "007"),    # numeric-looking TEXT must NOT become "'007"
    "T2": ("string", "'007"),   # existing apostrophe must NOT be doubled
    "T3": ("value", 42),        # number stays a number
    "T4": ("array", "=T3*2"),   # matrix formula keeps "=" and drops the surrounding braces
    "T5": ("empty", None),      # empty cell -> ""
    "T6": ("formula", "=1+2"),  # plain formula round-trips with "="
    "T7": ("string", "Hello"),  # plain text round-trips unchanged
}
CONTRACT_EXPECT = {
    "numericText": 'string:"007"',
    "apostropheText": 'string:"\'007"',
    "value": "number:42",
    "matrix": 'string:"=T3*2"',
    "empty": 'string:""',
    "formula": 'string:"=1+2"',
    "plain": 'string:"Hello"',
}


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _snapshot(sheet, address):
    cell = sheet.getCellRangeByName(address)
    return {
        "type": cell.getType().value,
        "formula": cell.getFormula(),
        "string": cell.getString(),
    }


def _seed_contract(sheet):
    for addr, (kind, payload) in CONTRACT_SEEDS.items():
        cell = sheet.getCellRangeByName(addr)
        if kind == "string":
            cell.setString(payload)
        elif kind == "value":
            cell.setValue(payload)
        elif kind == "formula":
            cell.setFormula(payload)
        elif kind == "array":
            # A real matrix formula: setArrayFormula stores it with braces, so the host's
            # brace-stripping path is exercised rather than a plain formula.
            cell.setArrayFormula(payload)
        elif kind == "empty":
            cell.setString("")


def _region_snapshot(sheet, addresses):
    return {addr: _snapshot(sheet, addr) for addr in addresses}


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        sheet = harness.sheet(doc)
        controller = doc.getCurrentController()
        sheet.getCellRangeByName("B2").setString(TEXT_SEED)
        sheet.getCellRangeByName("C2").setFormula(FORMULA_SEED)
        sheet.getCellRangeByName("D2").setValue(42)
        sheet.getCellRangeByName("E2").setString(UNSELECTED)
        _seed_contract(sheet)
        assert controller.select(sheet.getCellRangeByName("B2:C2")), "could not select B2:C2"
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        assert harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30), (
            f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}")
        assert harness.wait_cell(doc, "A1", MARKER, timeout=45, exact=False) is not None, (
            f"marker missing; log tail: {harness.read_log_lines()[mark:][-8:]!r}")

        addr_all = list(CONTRACT_SEEDS) + ["B2", "C2", "D2", "E2", "Z1"]
        settled = _region_snapshot(sheet, addr_all)
        undo = doc.getUndoManager()
        undo_titles = list(undo.getAllUndoActionTitles())

        report = {
            "A1": harness.cell_string(doc, 0, "A1"),
            "B2": _snapshot(sheet, "B2"),
            "C2": _snapshot(sheet, "C2"),
            "D2": _snapshot(sheet, "D2"),
            "E2": _snapshot(sheet, "E2"),
            "contract": json.loads(sheet.getCellRangeByName("Z1").getString() or "{}"),
            "undo_titles": undo_titles,
            "settled": settled,
        }
        # Undo every plugin action, then redo, and require an exact region round-trip.
        for _ in range(len(undo_titles)):
            if undo.isUndoPossible():
                undo.undo()
        after_undo = _region_snapshot(sheet, addr_all)
        for _ in range(len(undo_titles)):
            if undo.isRedoPossible():
                undo.redo()
        after_redo = _region_snapshot(sheet, addr_all)
        report["undo_clean"] = after_undo != settled
        report["redo_clean"] = after_redo == settled
    finally:
        _close(doc)

    b2 = report.get("B2", {})
    c2 = report.get("C2", {})
    d2 = report.get("D2", {})
    e2 = report.get("E2", {})
    # First: the fixture really ran the conversion. A failure here is not the red control.
    if b2.get("string") != CONVERTED:
        raise RuntimeError(
            "fixture did not convert B2 (not a valid red control): "
            + json.dumps(report, indent=2, ensure_ascii=False))

    # The red-control discriminator: with no working GetFormula the plugin flattens the formula
    # cell into text. This must be judged BEFORE the wider contract so a pre-slice artifact
    # reports the data-loss prediction, not a downstream probe mismatch.
    ok = (
        b2.get("type") == "TEXT"
        and b2.get("formula") == CONVERTED
        and c2.get("type") == "FORMULA"
        and c2.get("formula") == FORMULA_SEED
        and c2.get("string") == TEXT_SEED
        and d2.get("type") == "VALUE"
        and d2.get("formula") == "42"
        and e2.get("string") == UNSELECTED
    )
    if not ok:
        raise RuntimeError(
            "Calc formula read gate failed (C2 formula flattened): "
            + json.dumps(report, indent=2, ensure_ascii=False))

    contract = report.get("contract", {})
    # GetFormula contract: exact value AND type for every seeded cell, plus Z1 was written.
    if contract != CONTRACT_EXPECT:
        raise RuntimeError(
            "GetFormula contract mismatch:\n  got: "
            + json.dumps(contract, indent=2, ensure_ascii=False)
            + "\n  want: "
            + json.dumps(CONTRACT_EXPECT, indent=2, ensure_ascii=False))
    if not report.get("undo_clean") or not report.get("redo_clean"):
        raise RuntimeError(
            "Undo/Redo did not round-trip the document region: "
            + json.dumps({k: report.get(k) for k in ("undo_clean", "redo_clean")},
                         ensure_ascii=False))
    return report


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office)}
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"calc_formula_read: FAIL: {err}")
    print("calc_formula_read: PASS")
