// Node check of extension/js/api_shim.js with a fake __ph_call.
// Run: node tests/test_api_shim.js   (exit 0 = pass)
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const calls = [];
const store = { "Sheet1": { "A1:B2": [[1, 2], [3, 4]] } };
// GetFormula reads a fixed per-address map (the native side answers formula text or a value string).
const formulaStore = { "Sheet1": {} };
// Zero-based bounds for `calc.rangeBounds`, parsed from an A1-style address. The shim never parses an
// address itself, so the fake native side owns that translation (as src/api_bridge.cxx does).
// Whole-column ("A:A" / "A:C") and whole-row ("1:1" / "3:5") forms resolve to the full sheet bounds;
// `calc.rangeBounds` itself does NOT apply the 256-cell cap, so these must answer the whole span.
function boundsOf(addr) {
  const colIndex = (letters) => {
    let n = 0;
    for (const ch of letters) n = n * 26 + (ch.charCodeAt(0) - 64);
    return n - 1;
  };
  const MAX_ROW = 1048575;
  const MAX_COL = 16383;
  // One address part -> [column, row]; a missing row means a whole column, a missing column a whole row.
  const cell = (text) => {
    const m = /^([A-Z]*)(\d*)$/.exec(text);
    const hasCol = m[1] !== "";
    const hasRow = m[2] !== "";
    if (hasCol && !hasRow) return [colIndex(m[1]), null];        // whole column: A
    if (!hasCol && hasRow) return [null, Number(m[2]) - 1];      // whole row: 1
    return [colIndex(m[1]), Number(m[2]) - 1];                   // single cell: A1
  };
  const parts = addr.split(":");
  const [c1, r1] = cell(parts[0]);
  const [c2, r2] = cell(parts[parts.length - 1]);
  // A missing row on both ends is a whole-column range (rows 0..max); a missing column is whole-row
  // (columns 0..max). Both ends agree on which dimension is whole because such ranges never mix.
  if (r1 === null && r2 === null) {
    return [Math.min(c1, c2), 0, Math.max(c1, c2), MAX_ROW];
  }
  if (c1 === null && c2 === null) {
    return [0, Math.min(r1, r2), MAX_COL, Math.max(r1, r2)];
  }
  // Mirror the native normalisation: a reversed range ("C3:B2") must come back top-left first.
  return [Math.min(c1, c2), Math.min(r1, r2), Math.max(c1, c2), Math.max(r1, r2)];
}
const paragraphs = ["first", "second"];
// Live paragraph children: one text portion each, with the character properties the document has.
const paragraphChildren = [
  [{ text: "AB", props: { bold: false, italic: false, fontSize: 12, fontFamily: "Liberation Serif", color: [0, 0, 0], underline: false } },
   { text: "CD", props: { bold: true, italic: false, fontSize: 20, fontFamily: "Liberation Serif", color: [10, 20, 30], underline: true } }]
];
let paragraphChildProps = null;
const paragraphProps = [{ jc: "left", spacingAfter: 0 }, {}];
// The properties the live selection reports (writer.getTextPr with a null target).
let selectionProps = {
  bold: true, italic: false, fontSize: 20, fontFamily: "Liberation Serif",
  color: [10, 20, 30], underline: false
};
let selectionBounds = [25, 2, 26, 3];
let activeCell = [26, 3, "command title 1"];
// Writer document metadata language (writer.getCoreLanguage / writer.setCoreLanguage).
let coreLanguage = "en-US";
let activeCellError;
let addCommentError;
let iterationBounds = [25, 2, 26, 3];
const abortError = new Error("native iteration abort");
let abortThrows = true;
// When true, the session is a Writer document: calc.activeSheetName is absent
// (native call throws), exactly as in a real Writer session.
let writerSession = false;
// Body paragraph that contains the view cursor (writer.currentParagraph); null = not in a paragraph.
let currentParagraph = 1;
// Writer style catalogue: name -> {type, text:{...}, para:{...}}.
let styles = {
  "Heading 1": { type: "paragraph", text: { bold: true, fontSize: 14 }, para: { jc: "left", outlineLvl: 1 } },
  "Footnote Text": { type: "paragraph", text: {}, para: {} },
  "Strong": { type: "run", text: { bold: true }, para: {} }
};

// Writer search-hit registry, mirroring the native command-owned vector: hits are appended (ids never
// recycle) and carry the command generation they were found in. beginCommand() models beginUndoContext
// (a new generation invalidates every saved handle); it is what a real callCommand does per command.
let searchHits = [];
let searchGeneration = 0;
function beginCommand() {
  searchGeneration += 1;
  searchHits = [];
}

const fakeCall = function (name, argsJson) {
  const args = JSON.parse(argsJson);
  calls.push([name, args]);
  switch (name) {
    case "calc.activeSheetName":
      if (writerSession) throw new TypeError("no active sheet in a text document");
      return JSON.stringify("Sheet1");
    case "calc.activeCell":
      if (activeCellError) throw activeCellError;
      return JSON.stringify(activeCell);
    case "calc.addComment":
      if (addCommentError) throw addCommentError;
      return "true";
    case "calc.selection":
      if (args[0] !== "Sheet1") throw new TypeError("selection requires the active sheet");
      if (!selectionBounds) throw new TypeError("selection must be a single rectangular cell range");
      return JSON.stringify(selectionBounds);
    case "calc.getRange": return JSON.stringify(store[args[0]][args[1]]);
    case "calc.getFormula":
      if (args[1] === "B2:C2" || args[1] === "A1:B2") {
        throw new TypeError("getFormula requires a single cell");
      }
      return JSON.stringify(formulaStore[args[0]][args[1]]);
    case "calc.setRange": store[args[0]][args[1]] = args[2]; return "true";
    case "calc.rangeBounds": return JSON.stringify(boundsOf(args[1]));
    case "calc.iterationBounds":
      if (!iterationBounds) throw new RangeError("range must be valid and at most 256 cells");
      return JSON.stringify(iterationBounds);
    case "calc.abortIteration":
      if (abortThrows) throw abortError;
      return "null";
    case "calc.endIteration": return "null";
    case "calc.clear": return "true";
    case "calc.getNumberFormat": return JSON.stringify("yyyy-mm-dd");
    case "calc.setNumberFormat": return "true";
    case "calc.setFontName": return "true";
    case "writer.paragraphCount": return JSON.stringify(paragraphs.length);
    case "writer.currentParagraph": return JSON.stringify(currentParagraph);
    case "writer.paragraphText": return JSON.stringify(paragraphs[args[0]]);
    case "writer.paragraphChildCount": return JSON.stringify(paragraphChildren[args[0]].length);
    case "writer.paragraphChildText": return JSON.stringify(paragraphChildren[args[0]][args[1]].text);
    case "writer.removeChild":
      // Mirrors the native delete: empty that portion's text, keep the portion, false out of range.
      if (args[1] < 0 || args[1] >= paragraphChildren[args[0]].length) return "false";
      paragraphChildren[args[0]][args[1]].text = "";
      return "true";
    case "writer.clearParagraphChildren":
      // Mirrors RemoveAllElements: empty every portion (Writer keeps the empty ones).
      paragraphChildren[args[0]].forEach(function (part) { part.text = ""; });
      return "true";
    case "writer.deleteParagraph":
      // Mirrors the native delete: drop the whole paragraph; the only paragraph is a no-op.
      if (paragraphs.length <= 1) return "false";
      paragraphs.splice(args[0], 1);
      return "true";
    case "writer.getTextPr":
      // Mirrors the native reader: a target selects the properties to report.
      if (args[0] === null) return JSON.stringify(paragraphChildProps || selectionProps);
      if (args[0].kind === "paragraph") return JSON.stringify(paragraphChildProps || selectionProps);
      if (args[0].kind === "child") {
        const child = paragraphChildren[args[0].index][args[0].child];
        return JSON.stringify(child.props);
      }
      throw new TypeError("unknown getTextPr target");
    case "writer.appendText": paragraphs[args[1]] += args[0]; return "true";
    case "writer.insertText": return "true";
    case "writer.insertRuns": return "true";
    case "writer.insertRunAt": return "true";
    case "writer.selectParagraph": return "true";
    case "writer.appendParagraph":
      // Mirrors the native op: append one paragraph carrying the pushed text.
      paragraphs.push(args[0].map(function (s) { return s.text; }).join(""));
      return "true";
    case "writer.selectionText": return JSON.stringify("ALPHA");
    case "writer.setTextPr": return "true";
    case "writer.getCoreLanguage": return JSON.stringify(coreLanguage);
    case "writer.setCoreLanguage": coreLanguage = args[0]; return "true";
    case "writer.setParagraphTextPr": return "true";
    case "writer.getParaProps": return JSON.stringify(paragraphProps[args[0].index]);
    case "writer.setParaProps":
      Object.assign(paragraphProps[args[0].target.index], args[0].props);
      return "true";
    case "writer.searchAndReplace": return "null";
    case "writer.find": {
      // Mirrors the native search: literal, case-optional, document order, APPEND-ONLY hit vector. Each
      // search appends its hits and returns the {first,count,generation} slice, so ids never recycle.
      const found = args[0].text === "Alpha"
        ? (args[0].matchCase === true ? ["Alpha", "Alpha"] : ["Alpha", "Alpha", "alpha"])
        : (args[0].text === "absent" ? [] : null);
      if (found === null) throw new TypeError("unexpected find args");
      const first = searchHits.length;
      for (const t of found) searchHits.push({ text: t, generation: searchGeneration });
      return JSON.stringify({ first: first, count: found.length, generation: searchGeneration });
    }
    case "writer.searchHitText": {
      // A hit id is only valid while its owning command generation is running: a saved handle from an
      // earlier command is rejected natively, exactly as the native side does.
      const hit = searchHits[args[0]];
      if (!hit || hit.generation !== args[1] || args[1] !== searchGeneration) {
        throw new Error("search hit handle belongs to a previous command");
      }
      return JSON.stringify(hit.text);
    }
    case "writer.searchHitSetTextPr": {
      const hit = searchHits[args[0]];
      if (!hit || hit.generation !== args[1] || args[1] !== searchGeneration) {
        throw new Error("search hit handle belongs to a previous command");
      }
      return "true";
    }
    case "writer.paragraphRangeText": {
      // Mirrors the native read: one UTF-16 slice of the paragraph.
      const text = paragraphs[args[0]] || "";
      if (args[1] < 0 || args[2] < args[1] || args[2] > text.length) {
        throw new Error("paragraph range offsets out of range");
      }
      return JSON.stringify(text.slice(args[1], args[2]));
    }
    case "writer.rangeSelect": return "true";
    case "writer.replaceTextSmart": return "true";
    case "writer.insertTextForm": return JSON.stringify({ id: 0, generation: searchGeneration });
    case "writer.textFormSetPlaceholder": return "true";
    case "writer.textFormGetPlaceholder": return JSON.stringify("{world}");
    case "writer.textFormSetKey": return "true";
    case "writer.textFormGetKey": return JSON.stringify("WORLDKEY");
    case "writer.getStyle":
      return JSON.stringify(styles[args[0]] ? { name: args[0], type: styles[args[0]].type } : null);
    case "writer.createStyle":
      if (!styles[args[0].name]) styles[args[0].name] = { type: args[0].type, text: {}, para: {} };
      return JSON.stringify({ name: args[0].name, type: styles[args[0].name].type });
    case "writer.setStyleBasedOn":
      if (!styles[args[0].basedOn]) throw new Error("style not found: " + args[0].basedOn);
      styles[args[0].name].basedOn = args[0].basedOn;
      return "true";
    case "writer.getStyleProps":
      return JSON.stringify({ text: styles[args[0].name].text, para: styles[args[0].name].para });
    case "writer.setStyleProps":
      if (args[0].text) Object.assign(styles[args[0].name].text, args[0].text);
      if (args[0].para) Object.assign(styles[args[0].name].para, args[0].para);
      return "true";
    default: throw new Error("unknown " + name);
  }
};

const ctx = { __ph_call: fakeCall, JSON, Array, String, Error };
vm.createContext(ctx);
const src = fs.readFileSync(path.join(__dirname, "..", "extension", "js", "api_shim.js"), "utf8");
// Slice 58: the shim returns the command runner's private handle rotator (models CommandEngine
// retaining the completion value and calling it once per command).
ctx.rotateWriterEpoch = vm.runInContext(src, ctx);

const Api = ctx.Api;
assert.ok(Api, "Api must be defined");
assert.strictEqual(typeof Api.GetActiveSheet, "function");
assert.strictEqual(typeof Api.GetDocument, "function");

// Calc
const ws = Api.GetActiveSheet();
assert.strictEqual(ws.GetName(), "Sheet1");
const range = ws.GetRange("A1:B2");
assert.deepStrictEqual(range.GetValue(), [[1, 2], [3, 4]]);
// GetFormula: one cell. A formula cell answers "=" + its formula (a matrix cell's LO-only "{=…}" is
// normalised to "=…"); a non-formula cell answers GetValue2() — the value WITHOUT format. The native side
// deliberately does NOT return XCell.getFormula() for non-formula cells, because that prefixes
// numeric-looking literal text with an apostrophe (verified live: TEXT "007" -> "'007") and spells numbers
// with LO's General formatter instead of a JS number. The mock therefore answers the true native shapes.
formulaStore.Sheet1 = {
  C2: '="Жена"',  // formula
  B2: "Жена",     // literal text
  D2: 42,         // numeric value -> a bare JS number
  E2: "",         // empty cell
  N2: "007",      // numeric-looking literal text keeps its original spelling, no apostrophe
  P2: "'007",     // an existing apostrophe is not doubled
  M2: "=A3*2"     // matrix formula, braces stripped
};
assert.strictEqual(ws.GetRange("C2").GetFormula(), '="Жена"');
assert.strictEqual(ws.GetRange("B2").GetFormula(), "Жена");
assert.strictEqual(ws.GetRange("D2").GetFormula(), 42);
assert.strictEqual(typeof ws.GetRange("D2").GetFormula(), "number");
assert.strictEqual(ws.GetRange("E2").GetFormula(), "");
assert.strictEqual(ws.GetRange("N2").GetFormula(), "007");
assert.strictEqual(ws.GetRange("P2").GetFormula(), "'007");
assert.strictEqual(ws.GetRange("M2").GetFormula(), "=A3*2");
assert.strictEqual(calls[calls.length - 1][0], "calc.getFormula");
assert.throws(() => ws.GetRange("B2:C2").GetFormula(), /single cell/);
assert.throws(() => ws.GetRange("C2").GetFormula("x"), /expected no arguments/);
range.SetValue([[9, 8], [7, 6]]);
assert.deepStrictEqual(store.Sheet1["A1:B2"], [[9, 8], [7, 6]]);
ws.GetRange("C1").SetValue("x");
assert.deepStrictEqual(store.Sheet1["C1"], [["x"]]);

const beforeSelection = calls.length;
const selected = ws.GetSelection();
assert.ok(selected instanceof ctx.ApiRange);
assert.deepStrictEqual(calls.slice(beforeSelection), [["calc.selection", ["Sheet1"]]]);
store.Sheet1["Z3:AA4"] = [[10, 11], [12, 13]];
assert.deepStrictEqual(selected.GetValue(), [[10, 11], [12, 13]]);
assert.deepStrictEqual(calls[calls.length - 1], ["calc.getRange", ["Sheet1", "Z3:AA4"]]);
selectionBounds = [2, 0, 2, 0];
assert.strictEqual(ws.GetSelection().GetValue(), "x");
assert.throws(() => new ctx.ApiWorksheet("Other sheet").GetSelection(), /requires the active sheet/);
assert.deepStrictEqual(calls[calls.length - 1], ["calc.selection", ["Other sheet"]]);
selectionBounds = null;
assert.throws(() => ws.GetSelection(), /single rectangular cell range/);
assert.deepStrictEqual(calls[calls.length - 1], ["calc.selection", ["Sheet1"]]);

// Api.GetSelection() is exactly Api.GetActiveSheet().GetSelection(): it resolves the active sheet
// and then runs the same native selection read, returning a live ApiRange. It must pass through the
// active-sheet / single-rectangle errors, not swallow or reshape them.
selectionBounds = [2, 2, 2, 2];
store.Sheet1["C3"] = [["c3"]];
const beforeApiSelection = calls.length;
const apiSelected = Api.GetSelection();
assert.ok(apiSelected instanceof ctx.ApiRange);
assert.deepStrictEqual(calls.slice(beforeApiSelection), [
  ["calc.activeSheetName", []],
  ["calc.selection", ["Sheet1"]]
]);
assert.strictEqual(apiSelected.GetValue(), "c3");
assert.deepStrictEqual(calls[calls.length - 1], ["calc.getRange", ["Sheet1", "C3"]]);
// The active-sheet error passes through unchanged (a Writer session has no active sheet).
writerSession = true;
const beforeApiSelectionErr = calls.length;
assert.throws(() => Api.GetSelection(), /no active sheet in a text document/);
assert.deepStrictEqual(calls.slice(beforeApiSelectionErr), [["calc.activeSheetName", []]]);
writerSession = false;
// The single-rectangle error passes through unchanged.
selectionBounds = null;
assert.throws(() => Api.GetSelection(), /single rectangular cell range/);
selectionBounds = [25, 2, 26, 3];

const beforeActiveCell = calls.length;
const commentSheet = new ctx.ApiWorksheet("Sheet1");
const capturedCell = commentSheet.ActiveCell;
// ActiveCell is a real ApiRange (upstream apiBuilder.js:9447 returns new ApiRange), so it exposes the
// whole range surface, not a bespoke AddComment-only object.
assert.ok(capturedCell instanceof ctx.ApiRange, "ActiveCell must be an ApiRange");
assert.deepStrictEqual(calls.slice(beforeActiveCell), [["calc.activeCell", ["Sheet1"]]]);

activeCell = [0, 0, "command title 2"];
commentSheet._name = "Another sheet";
const nextCell = commentSheet.ActiveCell;
// AddComment(text) returns null on success (upstream returns an ApiComment; the host returns the
// documented null until a comment object exists) and forwards the captured command title.
assert.strictEqual(capturedCell.AddComment("Review this"), null);
assert.strictEqual(nextCell.AddComment("Check the total"), null);
assert.deepStrictEqual(calls.slice(beforeActiveCell + 1), [
  ["calc.activeCell", ["Another sheet"]],
  ["calc.addComment", ["Sheet1", "AA4", "command title 1", "Review this"]],
  ["calc.addComment", ["Another sheet", "A1", "command title 2", "Check the total"]]
]);

// A plain GetRange has no captured command title: it sends an empty title and the native side
// validates it by the editable-cell + unlocked-command guards. A multi-cell range is accepted here;
// the native side anchors the note on the range's top-left cell (MLR-61).
const plainRange = new ctx.ApiWorksheet("Sheet1").GetRange("B2:C3");
assert.strictEqual(plainRange.AddComment("Range note"), null);
assert.deepStrictEqual(calls[calls.length - 1],
  ["calc.addComment", ["Sheet1", "B2:C3", "", "Range note"]]);

// Empty / non-string text returns null and does NOT call the native side (upstream returns null).
const beforeEmptyComment = calls.length;
for (const args of [[], [undefined], [""], ["   "], [null], [1], [new String("text")]]) {
  assert.strictEqual(capturedCell.AddComment(...args), null);
}
assert.strictEqual(calls.length, beforeEmptyComment, "empty comment text must not reach native");
// An explicit author is a documented limit: refuse it loudly instead of dropping it silently.
assert.throws(() => capturedCell.AddComment("text", "John Smith"), /explicit comment author is not supported/);
assert.throws(() => capturedCell.AddComment("text", 1), /author must be a string/);
assert.strictEqual(calls.length, beforeEmptyComment, "a refused author must not reach native");

const beforeInvalidComment = calls.length;
for (const args of [["text", undefined], ["text", ""]]) {
  assert.strictEqual(capturedCell.AddComment(...args), null);
}
assert.strictEqual(calls.length, beforeInvalidComment + 2, "null/empty author is the default-author path");

for (const reason of ["stale command title", "existing note"]) {
  addCommentError = new Error(reason);
  assert.throws(() => capturedCell.AddComment("Review this"), (error) => error === addCommentError);
}
activeCellError = new Error("active cell is unavailable");
assert.throws(() => ws.ActiveCell, (error) => error === activeCellError);

const otherRange = new ctx.ApiWorksheet("Other sheet").GetRange("Z3:AA4");
let beforeRangeOp = calls.length;
const visited = [];
otherRange.ForEach((cell) => {
  assert.ok(cell instanceof ctx.ApiRange);
  visited.push(cell);
  assert.strictEqual(cell.GetNumberFormat(), "yyyy-mm-dd");
});
assert.strictEqual(new Set(visited).size, 4);
assert.deepStrictEqual(calls.slice(beforeRangeOp, beforeRangeOp + 12), [
  ["calc.iterationBounds", ["Other sheet", "Z3:AA4"]],
  ...["Z3", "AA3", "Z4", "AA4"].map((addr) => ["calc.getNumberFormat", ["Other sheet", addr]]),
  ["calc.endIteration", []]
]);

beforeRangeOp = calls.length;
iterationBounds = [0, 0, 0, 0];
ws.GetRange("A1").ForEach((cell) => {
  cell.ForEach(() => {});
  cell.GetNumberFormat();
});
assert.deepStrictEqual(calls.slice(beforeRangeOp), [
  ["calc.iterationBounds", ["Sheet1", "A1"]],
  ["calc.iterationBounds", ["Sheet1", "A1"]],
  ["calc.endIteration", []],
  ["calc.getNumberFormat", ["Sheet1", "A1"]],
  ["calc.endIteration", []]
]);

iterationBounds = [25, 2, 26, 3];
const originalError = new Error("callback failure");
for (const expected of [abortError, originalError]) {
  beforeRangeOp = calls.length;
  let visits = 0;
  assert.throws(() => otherRange.ForEach(() => {
    visits++;
    throw originalError;
  }), (error) => error === expected);
  assert.strictEqual(visits, 1);
  assert.deepStrictEqual(calls.slice(beforeRangeOp), [
    ["calc.iterationBounds", ["Other sheet", "Z3:AA4"]],
    ["calc.abortIteration", []]
  ]);
  abortThrows = false;
}

for (const bounds of [null, [0, 0, 0, 256]]) {
  beforeRangeOp = calls.length;
  iterationBounds = bounds;
  let visits = 0;
  assert.throws(() => range.ForEach(() => { visits++; }), /256 cells/);
  assert.strictEqual(visits, 0);
  assert.deepStrictEqual(calls.slice(beforeRangeOp), [["calc.iterationBounds", ["Sheet1", "A1:B2"]]]);
}
iterationBounds = [0, 0, 15, 15];
let maxVisits = 0;
ws.GetRange("A1:P16").ForEach(() => { maxVisits++; });
assert.strictEqual(maxVisits, 256);

beforeRangeOp = calls.length;
assert.strictEqual(range.Clear(), true);
assert.strictEqual(range.GetNumberFormat(), "yyyy-mm-dd");
assert.strictEqual(range.SetNumberFormat("yyyy-mm-dd"), true);
assert.strictEqual(range.SetFontName("Liberation Sans"), true);
assert.deepStrictEqual(calls.slice(beforeRangeOp), [
  ["calc.clear", ["Sheet1", "A1:B2"]],
  ["calc.getNumberFormat", ["Sheet1", "A1:B2"]],
  ["calc.setNumberFormat", ["Sheet1", "A1:B2", "yyyy-mm-dd"]],
  ["calc.setFontName", ["Sheet1", "A1:B2", "Liberation Sans"]]
]);
assert.throws(() => range.ForEach(), /expected one callback/);
assert.throws(() => range.ForEach("callback"), /expected one callback/);
assert.throws(() => range.ForEach(() => {}, undefined), /expected one callback/);
assert.throws(() => range.Clear(undefined), /expected no arguments/);
assert.throws(() => range.GetNumberFormat(undefined), /expected no arguments/);
assert.throws(() => range.SetNumberFormat(1), /expected one format string/);
assert.throws(() => range.SetNumberFormat("yyyy-mm-dd", undefined), /expected one format string/);
// SetFontName (MLR-59): one nonempty string, refused before any native call otherwise.
assert.throws(() => range.SetFontName(), /expected one nonempty font name/);
assert.throws(() => range.SetFontName(""), /expected one nonempty font name/);
assert.throws(() => range.SetFontName(1), /expected one nonempty font name/);
assert.throws(() => range.SetFontName("Arial", undefined), /expected one nonempty font name/);
assert.strictEqual(calls.length, beforeRangeOp + 4);

// ONLYOFFICE row/column addresses are 1-based, and the counts are sizes (not end indexes).
beforeRangeOp = calls.length;
assert.strictEqual(ws.GetRange("B2:C3").GetRow(), 2);
assert.strictEqual(ws.GetRange("B2:C3").GetCol(), 2);
assert.strictEqual(ws.GetRange("B2:C3").GetRowsCount(), 2);
assert.strictEqual(ws.GetRange("B2:C3").GetColumnsCount(), 2);
assert.strictEqual(ws.GetRange("AA10").GetRow(), 10);
assert.strictEqual(ws.GetRange("AA10").GetCol(), 27);
assert.strictEqual(ws.GetRange("AA10").GetRowsCount(), 1);
assert.strictEqual(ws.GetRange("AA10").GetColumnsCount(), 1);
// A reversed address must normalise to its top-left corner, not report row 3 / column 3.
assert.strictEqual(ws.GetRange("C3:B2").GetRow(), 2);
assert.strictEqual(ws.GetRange("C3:B2").GetCol(), 2);
assert.strictEqual(ws.GetRange("C3:B2").GetRowsCount(), 2);
assert.strictEqual(ws.GetRange("C3:B2").GetColumnsCount(), 2);

assert.deepStrictEqual(calls.slice(beforeRangeOp), [
  ["calc.rangeBounds", ["Sheet1", "B2:C3"]],
  ["calc.rangeBounds", ["Sheet1", "B2:C3"]],
  ["calc.rangeBounds", ["Sheet1", "B2:C3"]],
  ["calc.rangeBounds", ["Sheet1", "B2:C3"]],
  ["calc.rangeBounds", ["Sheet1", "AA10"]],
  ["calc.rangeBounds", ["Sheet1", "AA10"]],
  ["calc.rangeBounds", ["Sheet1", "AA10"]],
  ["calc.rangeBounds", ["Sheet1", "AA10"]],
  ["calc.rangeBounds", ["Sheet1", "C3:B2"]],
  ["calc.rangeBounds", ["Sheet1", "C3:B2"]],
  ["calc.rangeBounds", ["Sheet1", "C3:B2"]],
  ["calc.rangeBounds", ["Sheet1", "C3:B2"]]
]);

// GetRangeByNumber is 0-based upstream (apiBuilder.js:9749 stores the numbers verbatim in the bbox), while
// GetRow/GetCol are 1-based. So (3, 2) is C4 and reading it back reports 4 / 3. No native call is made:
// the shim composes the address itself (MLR-58).
{
  const beforeByNumber = calls.length;
  const byNumber = ws.GetRangeByNumber(3, 2);
  assert.strictEqual(byNumber._addr, "C4", "GetRangeByNumber(3, 2) is C4");
  assert.strictEqual(byNumber.GetRow(), 4, "row index 3 reads back 1-based 4");
  assert.strictEqual(byNumber.GetCol(), 3, "column index 2 reads back 1-based 3");
  assert.strictEqual(ws.GetRangeByNumber(0, 0)._addr, "A1", "the origin is A1");
  assert.strictEqual(ws.GetRangeByNumber(9, 26)._addr, "AA10", "col 26 is AA");
  // Only the two GetRow/GetCol reads reach native; GetRangeByNumber itself does not.
  assert.deepStrictEqual(calls.slice(beforeByNumber), [
    ["calc.rangeBounds", ["Sheet1", "C4"]],
    ["calc.rangeBounds", ["Sheet1", "C4"]],
  ]);
  assert.throws(() => ws.GetRangeByNumber(0), /two non-negative integer indexes/);
  assert.throws(() => ws.GetRangeByNumber(-1, 0), /two non-negative integer indexes/);
  assert.throws(() => ws.GetRangeByNumber(0.5, 0), /two non-negative integer indexes/);
  assert.throws(() => ws.GetRangeByNumber("1", 0), /two non-negative integer indexes/);
  assert.strictEqual(calls.length, beforeByNumber + 2, "invalid arguments never reach native");
}

// GetAddress(RowAbs, ColAbs, RefStyle, External, RelativeTo): xlA1 formatting over the native bounds.
// The shim must go through calc.rangeBounds and never parse the address string, so whole-column and
// whole-row ranges (which are not plain rectangles) answer correctly.
beforeRangeOp = calls.length;
assert.strictEqual(ws.GetRange("B2").GetAddress(), "B2");
assert.strictEqual(ws.GetRange("B2").GetAddress(true, true), "$B$2");
assert.strictEqual(ws.GetRange("B2").GetAddress(true, false), "B$2");
assert.strictEqual(ws.GetRange("B2").GetAddress(false, true), "$B2");
assert.strictEqual(ws.GetRange("B2").GetAddress(false, false, "xlA1"), "B2");
assert.strictEqual(ws.GetRange("A1:B2").GetAddress(), "A1:B2");
assert.strictEqual(ws.GetRange("A1:B2").GetAddress(true, true), "$A$1:$B$2");
assert.strictEqual(ws.GetRange("A:A").GetAddress(), "A:A");
assert.strictEqual(ws.GetRange("A:A").GetAddress(true, true), "$A:$A");
assert.strictEqual(ws.GetRange("1:1").GetAddress(), "1:1");
assert.strictEqual(ws.GetRange("1:1").GetAddress(true, true), "$1:$1");
assert.strictEqual(ws.GetRange("AA10").GetAddress(), "AA10");
assert.strictEqual(ws.GetRange("C3:B2").GetAddress(), "B2:C3", "a reversed range formats top-left first");
// Every call is one calc.rangeBounds probe on the range's own address; nothing touches cell data.
assert.deepStrictEqual(calls.slice(beforeRangeOp), [
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "A1:B2"]],
  ["calc.rangeBounds", ["Sheet1", "A1:B2"]],
  ["calc.rangeBounds", ["Sheet1", "A:A"]],
  ["calc.rangeBounds", ["Sheet1", "A:A"]],
  ["calc.rangeBounds", ["Sheet1", "1:1"]],
  ["calc.rangeBounds", ["Sheet1", "1:1"]],
  ["calc.rangeBounds", ["Sheet1", "AA10"]],
  ["calc.rangeBounds", ["Sheet1", "C3:B2"]]
]);

// The Address getter is GetAddress(true, true).
beforeRangeOp = calls.length;
assert.strictEqual(ws.GetRange("B2").Address, "$B$2");
assert.strictEqual(ws.GetRange("A1:B2").Address, "$A$1:$B$2");
assert.strictEqual(ws.GetRange("A:A").Address, "$A:$A");
assert.strictEqual(ws.GetRange("1:1").Address, "$1:$1");
assert.strictEqual(ws.GetRange("C3").Address, "$C$3");
assert.deepStrictEqual(calls.slice(beforeRangeOp), [
  ["calc.rangeBounds", ["Sheet1", "B2"]],
  ["calc.rangeBounds", ["Sheet1", "A1:B2"]],
  ["calc.rangeBounds", ["Sheet1", "A:A"]],
  ["calc.rangeBounds", ["Sheet1", "1:1"]],
  ["calc.rangeBounds", ["Sheet1", "C3"]]
]);

// Unproven upstream capabilities are refused loudly, before any native call.
for (const [call, pattern] of [
  [() => ws.GetRange("B2").GetAddress(false, false, "xlR1C1"), /RefStyle .* not supported/],
  [() => ws.GetRange("B2").GetAddress(false, false, "R1C1"), /RefStyle .* not supported/],
  [() => ws.GetRange("B2").GetAddress(false, false, "xlA1", true), /External references are not supported/],
  [() => ws.GetRange("B2").GetAddress(false, false, "xlA1", false, ws.GetRange("A1")), /RelativeTo is not supported/],
  [() => ws.GetRange("B2").GetAddress(false, false, "", false, "sheet"), /RelativeTo is not supported/]
]) {
  const beforeRefusal = calls.length;
  // The shim's TypeError is the vm realm's intrinsic, so match by name/message, not host prototype identity.
  assert.throws(call, (error) => error.name === "TypeError" && pattern.test(error.message));
  assert.strictEqual(calls.length, beforeRefusal, "a refused GetAddress must not reach the document");
}

// Writer
const doc = Api.GetDocument();
assert.strictEqual(doc.GetElementsCount(), 2);
assert.strictEqual(doc.GetElement(1).GetText(), "second");
const attached = doc.GetElement(0);
assert.strictEqual(attached.AddText(" more"), attached);
assert.deepStrictEqual(calls[calls.length - 1], ["writer.appendText", [" more", 0]]);
assert.strictEqual(attached.GetText(), "first more");
assert.strictEqual(doc.GetElementsCount(), 2);

// GetAllParagraphs(): every body paragraph, in the same order as GetElement(i). GetCurrentParagraph()
// returns that one paragraph, or null when the cursor is not in a body paragraph (e.g. a table cell).
{
  const all = doc.GetAllParagraphs();
  assert.ok(Array.isArray(all), "GetAllParagraphs must return an array");
  assert.strictEqual(all.length, 2);
  assert.ok(all[0] instanceof ctx.ApiParagraph && all[1] instanceof ctx.ApiParagraph);
  assert.strictEqual(all[0].GetText(), "first more");
  assert.strictEqual(all[1].GetText(), "second");
  assert.throws(() => doc.GetAllParagraphs(1), /expected no arguments/);
  assert.strictEqual(doc.GetCurrentParagraph().GetText(), "second");
  assert.throws(() => doc.GetCurrentParagraph(1), /expected no arguments/);
  currentParagraph = null;
  assert.strictEqual(doc.GetCurrentParagraph(), null);
  currentParagraph = 1;
}

// ApiParagraph.Select(): one native call that moves the selection onto this paragraph and true.
{
  const beforeSelect = calls.length;
  assert.strictEqual(doc.GetElement(1).Select(), true);
  assert.deepStrictEqual(calls.slice(beforeSelect), [["writer.selectParagraph", [1]]]);
  // Upstream takes no arguments; a detached paragraph has no document position and must not reach
  // the document at all.
  const beforeArity = calls.length;
  assert.throws(() => doc.GetElement(1).Select(1), /Select: expected no arguments/);
  assert.throws(() => Api.CreateParagraph().Select(), /detached paragraph cannot be selected/);
  assert.strictEqual(calls.length, beforeArity, "a refused Select must not reach the document");
}

// ApiDocument.Push(detached paragraph): one writer.appendParagraph call appends it at the body end.
{
  const beforePush = calls.length;
  const p = Api.CreateParagraph();
  p.AddElement(Api.CreateRun().SetBold(true).AddText("BRAVO"));
  p.AddText("CHARLIE");
  assert.strictEqual(doc.Push(p), true);
  assert.deepStrictEqual(calls.slice(beforePush), [[
    "writer.appendParagraph",
    [[{ text: "BRAVO", props: { bold: true } }, { text: "CHARLIE" }], null, null]
  ]]);
  // The pushed paragraph is now in the body (the fake appended it).
  assert.strictEqual(doc.GetElement(doc.GetElementsCount() - 1).GetText(), "BRAVOCHARLIE");

  // A repeat Push of the SAME detached paragraph is upstream's IsUseInDocument() -> false, no call.
  const beforeRepeat = calls.length;
  assert.strictEqual(doc.Push(p), false);
  assert.strictEqual(calls.length, beforeRepeat, "a repeat Push must not reach the document");

  // An EMPTY detached paragraph still appends one paragraph: [] segments, null props.
  const beforeEmpty = calls.length;
  assert.strictEqual(doc.Push(Api.CreateParagraph()), true);
  assert.deepStrictEqual(calls.slice(beforeEmpty), [["writer.appendParagraph", [[], null, null]]]);

  // Paragraph formatting set on the detached paragraph is carried through Push.
  const beforeProps = calls.length;
  const styled = Api.CreateParagraph();
  styled.SetJc("center");
  styled.SetSpacingAfter(240);
  styled.AddText("STYLED");
  assert.strictEqual(doc.Push(styled), true);
  assert.deepStrictEqual(calls.slice(beforeProps), [[
    "writer.appendParagraph",
    [[{ text: "STYLED" }], { jc: "center", spacingAfter: 240 }, null]
  ]]);

  // Wrong arity, and every receiver that is not a detached paragraph, are TypeErrors with ZERO
  // native calls. That covers a live paragraph (GetElement(0)), a run handle, a bare object and a
  // detached-but-already-pushed paragraph is handled above (false, no call).
  const beforeRefuse = calls.length;
  assert.throws(() => doc.Push(), /Push: expected one paragraph/);
  assert.throws(() => doc.Push(Api.CreateParagraph(), true), /Push: expected one paragraph/);
  assert.throws(() => doc.Push(Api.CreateRun()), /Push: expected a detached paragraph/);
  assert.throws(() => doc.Push(doc.GetElement(0)), /Push: expected a detached paragraph/);
  assert.throws(() => doc.Push({}), /Push: expected a detached paragraph/);
  assert.throws(() => doc.Push(null), /Push: expected a detached paragraph/);
  assert.strictEqual(calls.length, beforeRefuse, "a refused Push must not reach the document");
}

const beforeInsert = calls.length;
const detached = Api.CreateParagraph();
assert.strictEqual(detached.GetText(), "");
assert.strictEqual(detached.AddText("Hello ").AddText("world!"), detached);
assert.throws(() => detached.AddText({ text: "rich" }), /must be a string/);
assert.strictEqual(detached.GetText(), "Hello world!");
for (const invalid of [undefined, detached, [], new Array(1), [detached, detached],
                       [attached], [Object.create(detached)], [{ GetText: () => "rich" }]]) {
  assert.throws(() => doc.InsertContent(invalid), /one detached paragraph/);
}
assert.strictEqual(calls.length, beforeInsert);
assert.strictEqual(doc.InsertContent([detached]), true);
assert.deepStrictEqual(calls.slice(beforeInsert), [["writer.insertText", ["Hello world!"]]]);

// Upstream InsertContent(content, isInline, pr): real plugins (ai library, marinamoji) pass the 2nd
// boolean. isInline is accepted and ignored -- our only model is the caret insertion it means -- but a
// non-boolean and the unsupported 3rd `pr` object are refused before any native call, not dropped.
{
  const beforeInline = calls.length;
  assert.strictEqual(doc.InsertContent([Api.CreateParagraph().AddText("Hello world!")], true), true);
  assert.strictEqual(doc.InsertContent([Api.CreateParagraph().AddText("Hello world!")], false), true);
  assert.deepStrictEqual(calls.slice(beforeInline), [
    ["writer.insertText", ["Hello world!"]],
    ["writer.insertText", ["Hello world!"]],
  ]);
  for (const bad of [1, "true", {}, null]) {
    const b = calls.length;
    assert.throws(() => doc.InsertContent([Api.CreateParagraph().AddText("x")], bad),
                  /isInline must be a boolean/);
    assert.strictEqual(calls.length, b);
  }
  const b3 = calls.length;
  assert.throws(() => doc.InsertContent([Api.CreateParagraph().AddText("x")], true, { KeepTextOnly: true }),
                /insert options are not supported/);
  assert.strictEqual(calls.length, b3);
}

const beforeReplace = calls.length;
const search = { searchString: "%FIRST_NAME%", replaceString: "Ada Lovelace", matchCase: true };
const literal = { searchString: "a.*[b]$", replaceString: "", matchCase: true };
assert.strictEqual(doc.SearchAndReplace(search), undefined);
assert.strictEqual(doc.SearchAndReplace(literal), undefined);
assert.deepStrictEqual(calls.slice(beforeReplace), [
  ["writer.searchAndReplace", [search]],
  ["writer.searchAndReplace", [literal]]
]);
for (const invalid of [undefined, null, [], {}, Object.create(search),
                       { ...search, searchString: "" }, { ...search, searchString: 1 },
                       { ...search, replaceString: undefined }, { ...search, replaceString: null },
                       { ...search, matchCase: false }, { ...search, matchCase: "true" },
                       { ...search, matchCase: undefined }, { ...search, regex: true },
                       { ...search, extra: undefined }, { ...search, [Symbol("extra")]: true }]) {
  assert.throws(() => doc.SearchAndReplace(invalid), /SearchAndReplace/);
}
assert.throws(() => doc.SearchAndReplace(search, true), /SearchAndReplace/);
assert.strictEqual(calls.length, beforeReplace + 2);

// ReplaceTextSmart: one string per selected cell, row-major, written through the bounds of the
// cells that received a string. selectionBounds currently points at Z3:AA4 (2x2).
selectionBounds = [25, 2, 26, 3];
store.Sheet1["Z3:AA4"] = [["old1", "old2"], ["old3", "old4"]];
const beforeSmart = calls.length;
assert.strictEqual(Api.ReplaceTextSmart(["new1", "new2", "new3", "new4"], "\t", "\r"), true);
assert.deepStrictEqual(calls.slice(beforeSmart), [
  ["calc.activeSheetName", []],
  ["calc.selection", ["Sheet1"]],
  ["calc.getRange", ["Sheet1", "Z3:AA4"]],
  ["calc.setRange", ["Sheet1", "Z3:AA4", [["new1", "new2"], ["new3", "new4"]]]]
]);
assert.deepStrictEqual(store.Sheet1["Z3:AA4"], [["new1", "new2"], ["new3", "new4"]]);

// A shorter list is written row-major into the leading cells; the shim truncates the write
// rectangle to the cells it filled, so later cells are never included in the request.
store.Sheet1["Z3:AA4"] = [["a", "b"], ["c", "d"]];
assert.strictEqual(Api.ReplaceTextSmart(["only"], "\t", "\r"), true);
assert.deepStrictEqual(calls.at(-1), ["calc.setRange", ["Sheet1", "Z3:AA4", [["only"]]]]);
store.Sheet1["Z3:AA4"] = [["a", "b"], ["c", "d"]];
assert.strictEqual(Api.ReplaceTextSmart(["x", "y", "z"], "\t", "\r"), true);
assert.deepStrictEqual(calls.at(-1), ["calc.setRange", ["Sheet1", "Z3:AA4", [["x", "y"], ["z"]]]]);

// An empty list leaves the selection untouched and issues no write.
const beforeEmpty = calls.length;
assert.strictEqual(Api.ReplaceTextSmart([], "\t", "\r"), true);
assert.ok(calls.slice(beforeEmpty).every(function (c) { return c[0] !== "calc.setRange"; }));

// An over-long list is refused before any write.
const beforeTooMany = calls.length;
assert.throws(() => Api.ReplaceTextSmart(["1", "2", "3", "4", "5"], "\t", "\r"), /more strings than selected cells/);
assert.ok(calls.slice(beforeTooMany).every(function (c) { return c[0] !== "calc.setRange"; }));

// Argument validation: the array and every element must be strings, and the separators, if given, must be strings.
for (const invalid of [undefined, null, "text", [1], [null], [undefined], [["nested"]]]) {
  assert.throws(() => Api.ReplaceTextSmart(invalid, "\t", "\r"), /array of strings/);
}
assert.throws(() => Api.ReplaceTextSmart(["x"], 9, "\r"), /tab must be a string/);
assert.throws(() => Api.ReplaceTextSmart(["x"], "\t", 13), /newLine must be a string/);

// ReplaceTextSmart in Writer: no active sheet, so it falls back to one native
// writer.replaceTextSmart over the live selection: one native call carrying the per-paragraph
// strings (paragraph boundaries and formatting preserved; one Undo).
writerSession = true;
const beforeWriterSmart = calls.length;
assert.strictEqual(Api.ReplaceTextSmart(["p1", "p2"], "\t", "\r"), true);
// The probe is attempted (that is how the editor is detected) and must never
// reach calc.selection; the write is a single native call carrying the strings as an array.
assert.deepStrictEqual(calls.slice(beforeWriterSmart), [
  ["calc.activeSheetName", []],
  ["writer.replaceTextSmart", [["p1", "p2"]]]
]);
assert.strictEqual(Api.ReplaceTextSmart(["only"], "\t", "\r"), true);
assert.deepStrictEqual(calls.slice(beforeWriterSmart + 2), [
  ["calc.activeSheetName", []],
  ["writer.replaceTextSmart", [["only"]]]
]);
writerSession = false;

// --- Writer text runs: the shim must not fabricate formatting. ------------------------------
// A run is created detached, carries ONE property set, and its text is inserted as one native
// block when the paragraph is inserted. The shim must send the runs path, not flatten to text.
const run = Api.CreateRun().SetBold(true).SetItalic(true).SetFontSize(20).AddText("RAN");
assert.strictEqual(run.GetText(), "RAN");
assert.strictEqual(run.GetClassType(), "run");
assert.strictEqual(run.GetTextPr(), run, "GetTextPr returns the run itself, as ApiRun extends ApiTextPr");
const runsParagraph = Api.CreateParagraph();
// Upstream AddElement returns a BOOLEAN, not the paragraph.
assert.strictEqual(runsParagraph.AddElement(run), true);
assert.strictEqual(runsParagraph.AddText("TAIL"), runsParagraph);
assert.strictEqual(runsParagraph.GetText(), "RANTAIL");
let beforeRuns = calls.length;
assert.strictEqual(Api.GetDocument().InsertContent([runsParagraph]), true);
assert.deepStrictEqual(calls.slice(beforeRuns), [[
  "writer.insertRuns",
  [[
    { text: "RAN", props: { bold: true, italic: true, fontSize: 20 } },
    { text: "TAIL" }
  ]]
]]);
// A run cannot be inserted twice, and only runs are accepted; upstream AddElement RETURNS false for both
// (word/apiBuilder.js:11487 IsUseInDocument / private_IsSupportedParaElement), it does not throw.
assert.strictEqual(runsParagraph.AddElement(run), false, "a run already in the document returns false");
assert.strictEqual(Api.CreateParagraph().AddElement({}), false, "unsupported element type returns false");
// Index-position insert: a numeric 2nd arg splices the run before part nPos. `nPos === length` appends.
const spliceHost = Api.CreateParagraph().AddText("AB");
const spliceRun = Api.CreateRun().SetBold(true).AddText("XY");
assert.strictEqual(spliceHost.AddElement(spliceRun, 0), true);
assert.strictEqual(spliceHost.GetText(), "XYAB", "numeric nPos splices before the part at that index");
// ... and the native op is used (not appendText) for a live paragraph at an index.
writerSession = true;
let beforeRunAt = calls.length;
const liveParagraph = Api.GetDocument().GetElement(0);
const liveRun = Api.CreateRun().SetBold(true).AddText("XY");
assert.strictEqual(liveParagraph.AddElement(liveRun, 1), true);
assert.deepStrictEqual(calls.slice(beforeRunAt), [
  ["writer.insertRunAt", [0, 1, [{ text: "XY", props: { bold: true } }]]]
]);
// Omitting nPos appends (null tells native to insert at the paragraph end).
beforeRunAt = calls.length;
const liveRun2 = Api.CreateRun().AddText("ZZ");
assert.strictEqual(liveParagraph.AddElement(liveRun2), true);
assert.deepStrictEqual(calls.slice(beforeRunAt), [
  ["writer.insertRunAt", [0, null, [{ text: "ZZ", props: {} }]]]
]);
// nPos outside 0..count returns false (upstream's `nPos < 0 || nPos > Content.length - 1`), no edit.
var badIndexParagraph = Api.CreateParagraph().AddText("A");
assert.strictEqual(badIndexParagraph.AddElement(Api.CreateRun().AddText("x"), -1), false);
assert.strictEqual(badIndexParagraph.AddElement(Api.CreateRun().AddText("y"), 1.5), false);
assert.strictEqual(badIndexParagraph.AddElement(Api.CreateRun().AddText("z"), 5), false);
assert.strictEqual(badIndexParagraph.GetText(), "A", "a refused index leaves the paragraph unchanged");
// Appending a run into a LIVE paragraph at nPos === count also works (native answers true).
beforeRunAt = calls.length;
const liveRun3 = Api.CreateRun().AddText("ZZ2");
assert.strictEqual(Api.GetDocument().GetElement(0).AddElement(liveRun3, 2), true);
assert.deepStrictEqual(calls.slice(beforeRunAt), [
  ["writer.insertRunAt", [0, 2, [{ text: "ZZ2", props: {} }]]]
]);
writerSession = false;

// --- Writer inline images: Api.CreateImage + AddDrawing + InsertContent (MLR-65). -------------
// The image travels as its own {image:{src,widthEmu,heightEmu}} segment so the native side inserts
// a real inline frame; it must never be flattened into a text segment.
const IMG_SRC = "data:image/png;base64,iVBORw0KGgo=";
const image = Api.CreateImage(IMG_SRC, 457200, 228600);
assert.strictEqual(image.GetClassType(), "image");
const imageParagraph = Api.CreateParagraph().AddText("AA");
// Upstream AddDrawing returns the ApiRun that holds the drawing (word/apiBuilder.js:11527).
const imageRun = imageParagraph.AddDrawing(image);
assert.ok(imageRun && imageRun.GetClassType() === "run", "AddDrawing returns an ApiRun");
assert.strictEqual(imageParagraph.AddText("BB"), imageParagraph);
let beforeImage = calls.length;
assert.strictEqual(Api.GetDocument().InsertContent([imageParagraph]), true);
assert.deepStrictEqual(calls.slice(beforeImage), [[
  "writer.insertRuns",
  [[
    { text: "AA" },
    { image: { src: IMG_SRC, widthEmu: 457200, heightEmu: 228600 } },
    { text: "BB" }
  ]]
]]);
// ApiImage.SetWrappingStyle("inFront") (MLR-72): upstream's ApiDrawing method, carried on ApiImage,
// toggles only THIS image and travels as an optional `wrapping` field on its image segment.
const wrapImage = Api.CreateImage(IMG_SRC, 3600000, 3600000);
assert.strictEqual(wrapImage.SetWrappingStyle("inFront"), true);
const wrapParagraph = Api.CreateParagraph().AddText("AA");
assert.ok(wrapParagraph.AddDrawing(wrapImage), "AddDrawing after SetWrappingStyle returns an ApiRun");
assert.strictEqual(wrapParagraph.AddText("BB"), wrapParagraph);
beforeImage = calls.length;
assert.strictEqual(Api.GetDocument().InsertContent([wrapParagraph]), true);
assert.deepStrictEqual(calls.slice(beforeImage), [[
  "writer.insertRuns",
  [[
    { text: "AA" },
    { image: { src: IMG_SRC, widthEmu: 3600000, heightEmu: 3600000, wrapping: "inFront" } },
    { text: "BB" }
  ]]
]]);
// "inline" is a legal explicit value; every other upstream string returns false and mutates nothing.
const inlineImage = Api.CreateImage(IMG_SRC, 100, 100);
assert.strictEqual(inlineImage.SetWrappingStyle("inline"), true);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("square"), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("tight"), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("through"), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("topAndBottom"), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("behind"), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle(""), false);
assert.strictEqual(Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle("infront"), false, "case-sensitive");
assert.throws(() => Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle(), /one string/);
assert.throws(() => Api.CreateImage(IMG_SRC, 100, 100).SetWrappingStyle(7), /one string/);
// An explicit "inline" image still travels with its wrapping value; an image that never called
// SetWrappingStyle keeps today's segment shape exactly (no `wrapping` key at all).
const inlineParagraph = Api.CreateParagraph();
inlineParagraph.AddDrawing(inlineImage);
const plainParagraph = Api.CreateParagraph();
plainParagraph.AddDrawing(Api.CreateImage(IMG_SRC, 100, 100));
beforeImage = calls.length;
Api.GetDocument().Push(inlineParagraph);
Api.GetDocument().Push(plainParagraph);
assert.deepStrictEqual(calls.slice(beforeImage), [
  ["writer.appendParagraph",
    [[{ image: { src: IMG_SRC, widthEmu: 100, heightEmu: 100, wrapping: "inline" } }], null, null]],
  ["writer.appendParagraph",
    [[{ image: { src: IMG_SRC, widthEmu: 100, heightEmu: 100 } }], null, null]],
]);
// A drawing is single-use and only an image is modelled; both answer null like upstream, no call.
beforeImage = calls.length;
assert.strictEqual(imageParagraph.AddDrawing(image), null, "an image already in the document is refused");
assert.strictEqual(imageParagraph.AddDrawing({}), null, "a non-drawing is refused");
assert.strictEqual(imageParagraph.AddDrawing(Api.CreateRun()), null, "a run is not a drawing");
assert.strictEqual(calls.length, beforeImage, "a refused AddDrawing must not reach the document");
// A non-positive/non-finite size or an empty source is refused loudly, not silently inserted.
assert.throws(() => Api.CreateImage(IMG_SRC, 0, 100), /positive EMU/);
assert.throws(() => Api.CreateImage(IMG_SRC, 100, -5), /positive EMU/);
assert.throws(() => Api.CreateImage(IMG_SRC, Infinity, 100), /positive EMU/);
assert.throws(() => Api.CreateImage("", 100, 100), /expected \(src, widthEmu, heightEmu\)/);
assert.throws(() => Api.CreateImage(IMG_SRC, "100", 100), /positive EMU/);
// Push carries a detached image part the same way (appendParagraph shares partsToSegments).
const pushParagraph = Api.CreateParagraph();
pushParagraph.AddDrawing(Api.CreateImage(IMG_SRC, 360, 360));
beforeImage = calls.length;
assert.strictEqual(Api.GetDocument().Push(pushParagraph), true);
assert.deepStrictEqual(calls.slice(beforeImage), [[
  "writer.appendParagraph",
  [[{ image: { src: IMG_SRC, widthEmu: 360, heightEmu: 360 } }], null, null]
]]);

// A LIVE AddDrawing must append to ITS paragraph by index, not insert at the live caret: a caret-based
// insert (writer.insertRuns) lands in whatever paragraph the user selected. The indexed owner is
// writer.insertRunAt with a null position (append at this paragraph's end).
{
  const liveParaHandle = Api.GetDocument().GetElement(0);
  const beforeLive = calls.length;
  const liveRun = liveParaHandle.AddDrawing(Api.CreateImage(IMG_SRC, 120, 120));
  assert.ok(liveRun && liveRun.GetClassType() === "run", "live AddDrawing returns an ApiRun");
  assert.deepStrictEqual(calls.slice(beforeLive), [[
    "writer.insertRunAt",
    [0, null, [{ image: { src: IMG_SRC, widthEmu: 120, heightEmu: 120 } }]]
  ]], "live AddDrawing must address its own paragraph, not the caret");

  // A live AddDrawing must NOT consume the image unless the insert actually happened: a native
  // refusal (false) leaves the same ApiImage usable at a fresh receiver.
  const retryImage = Api.CreateImage(IMG_SRC, 60, 60);
  const beforeRetry = calls.length;
  let refused = false;
  const realPhCall = ctx.__ph_call;
  ctx.__ph_call = function (name, argsJson) {
    if (name === "writer.insertRunAt" && !refused) {
      const args = JSON.parse(argsJson);
      if (args[0] === 0) {
        refused = true;
        calls.push([name, args]);
        return "false"; // a native refusal after the request reached the document
      }
    }
    return realPhCall(name, argsJson);
  };
  try {
    assert.strictEqual(liveParaHandle.AddDrawing(retryImage), null, "a refused live AddDrawing answers null");
  } finally {
    ctx.__ph_call = realPhCall;
  }
  assert.strictEqual(refused, true, "the refused AddDrawing reached the native side");
  assert.ok(calls.length > beforeRetry);
  // The same image is still unused, so a fresh paragraph accepts it.
  const freshPara = Api.GetDocument().GetElement(1);
  const beforeSuccess = calls.length;
  const retriedRun = freshPara.AddDrawing(retryImage);
  assert.ok(retriedRun && retriedRun.GetClassType() === "run", "a refused image must be retryable");
  assert.deepStrictEqual(calls.slice(beforeSuccess), [[
    "writer.insertRunAt",
    [1, null, [{ image: { src: IMG_SRC, widthEmu: 60, heightEmu: 60 } }]]
  ]], "the retried image lands on the fresh receiver");
}

// SetColor is validated (0..255 integers) and travels as an [r,g,b] triple.
assert.throws(() => Api.CreateTextPr().SetColor(300, 0, 0), /0\.\.255/);
assert.throws(() => Api.CreateTextPr().SetColor(1.5, 0, 0), /must be integers/);
// ApiColor value object (upstream returns {r,g,b} from GetRGB, a "#RRGGBB" string from GetHex).
// The shim runs in its own VM realm, so assert the components (deepStrictEqual rejects a
// structurally equal object from another realm).
function rgbOf(color) {
  const rgb = color.GetRGB();
  return [rgb.r, rgb.g, rgb.b];
}
const hexColor = Api.HexColor("#0A141E");
assert.deepStrictEqual(rgbOf(hexColor), [10, 20, 30]);
assert.strictEqual(hexColor.GetHex(), "#0A141E");
assert.strictEqual(hexColor.GetClassType(), "color");
assert.strictEqual(hexColor.IsAutoColor(), false);
assert.strictEqual(hexColor.IsThemeColor(), false);
// HexColor strips "#" and treats an unparsable string as black (0), not an error.
assert.strictEqual(Api.HexColor("0a141e").GetHex(), "#0A141E");
assert.deepStrictEqual(rgbOf(Api.HexColor("zzz")), [0, 0, 0]);
assert.deepStrictEqual(rgbOf(Api.RGB(10, 20, 30)), [10, 20, 30]);
assert.strictEqual(Api.AutoColor().IsAutoColor(), true);
assert.deepStrictEqual(Api.CreateTextPr().GetColor(), null, "unset colour reads null");
// SetColor accepts both upstream forms and both collapse to the same value.
const colorFromApi = Api.CreateTextPr().SetColor(Api.HexColor("#0A141E"));
assert.deepStrictEqual(rgbOf(colorFromApi.GetColor()), [10, 20, 30]);
const colorLegacy = Api.CreateTextPr().SetColor(10, 20, 30, false);
assert.deepStrictEqual(rgbOf(colorLegacy.GetColor()), [10, 20, 30]);
// Legacy auto form and null clear the colour.
assert.strictEqual(Api.CreateTextPr().SetColor(1, 2, 3, true).GetColor(), null);
assert.strictEqual(Api.CreateTextPr().SetColor(null).GetColor(), null);
assert.throws(() => Api.CreateTextPr().SetColor("red"), /expected an ApiColor or null/);
assert.throws(() => Api.CreateTextPr().SetColor(1, 2, 3, "x"), /isAuto must be a boolean/);
// A live snapshot with a mixed (null) colour reads null, not an invented black.
const snapColor = (function () { const p = Api.CreateTextPr(); p._snapshot = { color: null }; return p; })();
assert.strictEqual(snapColor.GetColor(), null);
const snapConcrete = (function () { const p = Api.CreateTextPr(); p._snapshot = { color: [1, 2, 3] }; return p; })();
assert.deepStrictEqual(rgbOf(snapConcrete.GetColor()), [1, 2, 3]);
// Character-property getters report what this object carries; unset reads as the documented default.
const getterPr = Api.CreateTextPr()
  .SetBold(true).SetItalic(false).SetFontSize(18).SetFontFamily("Serif").SetUnderline(true);
assert.strictEqual(getterPr.GetBold(), true);
assert.strictEqual(getterPr.GetItalic(), false);
assert.strictEqual(getterPr.GetFontSize(), 18);
assert.strictEqual(getterPr.GetFontFamily(), "Serif");
assert.strictEqual(getterPr.GetUnderline(), true);
const emptyPr = Api.CreateTextPr();
assert.strictEqual(emptyPr.GetBold(), false);
assert.strictEqual(emptyPr.GetFontSize(), 0);
assert.strictEqual(emptyPr.GetUnderline(), false);
assert.throws(() => getterPr.GetBold(1), /expected no arguments/);
assert.throws(() => getterPr.SetUnderline("yes"), /expected one boolean/);
// A run inherits the getters and reports its own properties.
const getterRun = Api.CreateRun().SetBold(true).AddText("G");
assert.strictEqual(getterRun.GetBold(), true);

// SetUnderline reaches the native character-property map (CharUnderline) alongside the other setters.
const underscored = Api.CreateRun().SetUnderline(true).AddText("U");
const underscoredParagraph = Api.CreateParagraph();
underscoredParagraph.AddElement(underscored);
beforeRuns = calls.length;
Api.GetDocument().InsertContent([underscoredParagraph]);
assert.deepStrictEqual(calls.slice(beforeRuns), [[
  "writer.insertRuns",
  [[{ text: "U", props: { underline: true } }]]
]]);
const colored = Api.CreateRun().SetColor(10, 20, 30).AddText("C");
const coloredParagraph = Api.CreateParagraph();
coloredParagraph.AddElement(colored);
beforeRuns = calls.length;
Api.GetDocument().InsertContent([coloredParagraph]);
assert.deepStrictEqual(calls.slice(beforeRuns), [[
  "writer.insertRuns",
  [[{ text: "C", props: { color: [10, 20, 30] } }]]
]]);
// A plain detached paragraph still uses the single-string insertion path (no behaviour change).
const plain = Api.CreateParagraph().AddText("Hello world!");
beforeRuns = calls.length;
Api.GetDocument().InsertContent([plain]);
assert.deepStrictEqual(calls.slice(beforeRuns), [["writer.insertText", ["Hello world!"]]]);

// --- Writer selection range: ApiDocument.GetRangeBySelect + SetTextPr. ---------------------
// Upstream formatting plugins (texthighlighter, textcleaner, zotero) call
// `range.SetTextPr(Api.CreateTextPr()...)` on the live selection after `range.GetText()`.
writerSession = true;
let beforeRange = calls.length;
const selectedRange = Api.GetDocument().GetRangeBySelect();
assert.deepStrictEqual(calls.slice(beforeRange), [["calc.activeSheetName", []]]);
assert.strictEqual(selectedRange.GetClassType(), "range");
assert.strictEqual(selectedRange.GetText(), "ALPHA");
assert.deepStrictEqual(calls.slice(beforeRange + 1), [["writer.selectionText", []]]);
const rangePr = Api.CreateTextPr().SetBold(true).SetFontSize(20);
beforeRange = calls.length;
assert.strictEqual(selectedRange.SetTextPr(rangePr), selectedRange);
// The formatting travels as the plain property object; nothing is inserted or re-selected.
assert.deepStrictEqual(calls.slice(beforeRange), [["writer.setTextPr", [{ bold: true, fontSize: 20 }]]]);
// A non-ApiTextPr is refused before any native call, and writes no native op.
for (const bad of [undefined, {}, { _props: {} }, "bold"]) {
  beforeRange = calls.length;
  assert.throws(() => selectedRange.SetTextPr(bad), /expected one ApiTextPr/);
  assert.strictEqual(calls.length, beforeRange);
}
writerSession = false;
// In Calc the same name is the cell selection, and cell character formatting is NOT emulated.
selectionBounds = [25, 2, 26, 3];
beforeRange = calls.length;
const calcSelection = Api.GetDocument().GetRangeBySelect();
assert.ok(calcSelection instanceof ctx.ApiRange);
assert.deepStrictEqual(calls.slice(beforeRange), [
  ["calc.activeSheetName", []],
  ["calc.selection", ["Sheet1"]]
]);
assert.throws(() => calcSelection.SetTextPr(rangePr), /not supported on Calc ranges/);

// --- Slice 34: strikeout / double-strikeout / caps / small-caps / spacing. ------------------
// All five setters validate exactly one argument and return `this`; one formatted run is sent as ONE
// writer.setTextPr call (through SetTextPr) carrying the whole property object. `spacing` is stored
// verbatim in TWIPS; the native side converts to CharKerning (1/100 mm).
writerSession = true;
const extraPr = Api.CreateTextPr()
  .SetStrikeout(true).SetDoubleStrikeout(true).SetCaps(true).SetSmallCaps(true).SetSpacing(240);
assert.strictEqual(extraPr.GetStrikeout(), true);
assert.strictEqual(extraPr.GetDoubleStrikeout(), true);
assert.strictEqual(extraPr.GetCaps(), true);
assert.strictEqual(extraPr.GetSmallCaps(), true);
assert.strictEqual(extraPr.GetSpacing(), 240);
const extraRange = Api.GetDocument().GetRangeBySelect();
let beforeExtra = calls.length;
assert.strictEqual(extraRange.SetTextPr(extraPr), extraRange);
assert.deepStrictEqual(calls.slice(beforeExtra), [[
  "writer.setTextPr",
  [{ strikeout: true, doubleStrikeout: true, caps: true, smallCaps: true, spacing: 240 }]
]]);
// --- ApiTextRange.SetColor: Format>Color shape (example_search_and_change_text_background_color). ---
// SetColor(r,g,b,isAuto) validates through ApiTextPr.SetColor and writes {color:[r,g,b]} natively on
// the same writer.setTextPr path SetTextPr uses; it returns the range for chaining.
const colorRange = Api.GetDocument().GetRangeBySelect();
let beforeColor = calls.length;
assert.strictEqual(colorRange.SetColor(0xEE, 0x33, 0x22, false), colorRange);
assert.deepStrictEqual(calls.slice(beforeColor), [["writer.setTextPr", [{ color: [0xEE, 0x33, 0x22] }]]]);
// Reset form: SetColor(null,null,null,true) clears the explicit colour (color:null).
beforeColor = calls.length;
assert.strictEqual(colorRange.SetColor(null, null, null, true), colorRange);
assert.deepStrictEqual(calls.slice(beforeColor), [["writer.setTextPr", [{ color: null }]]]);
// Out-of-range / non-integer components are refused by the shared validator before any native call.
beforeColor = calls.length;
for (const fn of [
  () => colorRange.SetColor(256, 0, 0, false),
  () => colorRange.SetColor(-1, 0, 0, false),
  () => colorRange.SetColor(1.5, 0, 0, false),
  () => colorRange.SetColor("1", 0, 0, false)
]) {
  assert.throws(fn, (err) => err.name === "RangeError", "SetColor must reject bad components");
}
assert.strictEqual(calls.length, beforeColor, "a refused SetColor must not reach the document");
// SetSpacing(null) clears the property and must read back as null, not be coerced to 0.
assert.strictEqual(Api.CreateTextPr().SetSpacing(null).GetSpacing(), null);
// Every setter refuses bad arity/type with a TypeError and reaches no native call.
beforeExtra = calls.length;
// The shim runs in its own vm realm, so its TypeError is not this realm's: assert the name.
const throwsTypeError = (fn, message) => assert.throws(fn, (err) => err.name === "TypeError", message);
for (const fn of [
  () => Api.CreateTextPr().SetStrikeout("yes"),
  () => Api.CreateTextPr().SetStrikeout(),
  () => Api.CreateTextPr().SetDoubleStrikeout(1),
  () => Api.CreateTextPr().SetCaps(null),
  () => Api.CreateTextPr().SetSmallCaps(),
  () => Api.CreateTextPr().SetSpacing("20"),
  () => Api.CreateTextPr().SetSpacing(Infinity),
  () => Api.CreateTextPr().SetSpacing(),
  () => Api.CreateTextPr().SetSpacing(1, 2)
]) {
  throwsTypeError(fn);
}
assert.strictEqual(calls.length, beforeExtra, "a refused setter must not reach a native call");
// An unset detached property reads its documented default; a live mixed snapshot keeps null.
const emptyExtra = Api.CreateTextPr();
assert.strictEqual(emptyExtra.GetStrikeout(), false);
assert.strictEqual(emptyExtra.GetDoubleStrikeout(), false);
assert.strictEqual(emptyExtra.GetCaps(), false);
assert.strictEqual(emptyExtra.GetSmallCaps(), false);
assert.strictEqual(emptyExtra.GetSpacing(), 0);
paragraphChildProps = { bold: false, italic: false, fontSize: 12, fontFamily: "Liberation Serif",
                        color: [0, 0, 0], underline: false, strikeout: null, spacing: null };
const mixedExtra = Api.GetDocument().GetElement(0).GetTextPr();
assert.strictEqual(mixedExtra.GetStrikeout(), null, "mixed strikeout -> null, not false");
assert.strictEqual(mixedExtra.GetSpacing(), null, "mixed spacing -> null, not 0");
assert.strictEqual(mixedExtra.GetCaps(), false, "a concrete property stays concrete");
paragraphChildProps = null;
writerSession = false;

// --- Live character-property READS (writer.getTextPr). -----------------------------------------
// A paragraph answers with its run-like children; GetElement(i) is a run handle that reads its own
// text and character properties back from the document, which is the shape upstream plugins use
// (`GetElement(j).GetTextPr().GetBold()`).
writerSession = true;
const livePara = Api.GetDocument().GetElement(0);
let beforeRead = calls.length;
assert.strictEqual(livePara.GetElementsCount(), 2);
assert.deepStrictEqual(calls.slice(beforeRead), [["writer.paragraphChildCount", [0]]]);
// An out-of-range index answers null (upstream word/apiBuilder.js:11337), it does not throw.
assert.strictEqual(livePara.GetElement(2), null);
assert.strictEqual(livePara.GetElement(-1), null);
assert.throws(() => livePara.GetElement(1.5), /expected an integer index/);
assert.throws(() => livePara.GetElementsCount(1), /expected no arguments/);

// RemoveElement(nPos) / RemoveAllElements() (word/apiBuilder.js:11359/:11380) return a boolean and
// leave one empty run behind (upstream CorrectContent), never a missing element.
{
  const before = calls.length;
  assert.strictEqual(livePara.RemoveElement(0), true);
  assert.deepStrictEqual(calls.slice(before), [["writer.removeChild", [0, 0]]]);
  assert.strictEqual(livePara.GetElement(0).GetText(), "");
  // Out of range / non-integer / no argument are refused without a native call.
  const b2 = calls.length;
  assert.strictEqual(livePara.RemoveElement(-1), false);
  assert.strictEqual(livePara.RemoveElement(1.5), false);
  assert.strictEqual(livePara.RemoveElement("0"), false);
  assert.throws(() => livePara.RemoveElement(), /expected one position/);
  assert.throws(() => livePara.RemoveElement(0, 1), /expected one position/);
  assert.strictEqual(calls.length, b2, "a refused RemoveElement must not reach the document");
  // A positive index is validated natively against the real child count (returns false there).
  assert.strictEqual(livePara.RemoveElement(5), false);
  assert.deepStrictEqual(calls.slice(b2), [["writer.removeChild", [0, 5]]]);
  assert.strictEqual(livePara.RemoveAllElements(), true);
  assert.deepStrictEqual(calls.slice(b2), [
    ["writer.removeChild", [0, 5]],
    ["writer.clearParagraphChildren", [0]],
  ]);
  assert.throws(() => livePara.RemoveAllElements(0), /expected no arguments/);
  // Restore the shared fixture for the read assertions below.
  paragraphChildren[0][0].text = "AB";
  paragraphChildren[0][1].text = "CD";
}

// Delete() (word/apiBuilder.js:11397) removes the paragraph and its mark: one writer.deleteParagraph call
// with the paragraph's live index, answering its boolean.
{
  const before = calls.length;
  assert.strictEqual(doc.GetElement(1).Delete(), true);
  assert.deepStrictEqual(calls.slice(before), [["writer.deleteParagraph", [1]]]);
  // Upstream takes no arguments; a detached paragraph has no parent position, so its Delete never
  // reaches the document -- true the first time, then false once it is gone.
  const beforeArity = calls.length;
  assert.throws(() => doc.GetElement(1).Delete(1), /Delete: expected no arguments/);
  assert.strictEqual(calls.length, beforeArity, "a refused Delete must not reach the document");
  const detachedP = Api.CreateParagraph();
  assert.strictEqual(detachedP.Delete(), true, "a detached Delete reports true once");
  assert.strictEqual(detachedP.Delete(), false, "a second detached Delete reports false");
  assert.strictEqual(calls.length, beforeArity, "a detached Delete must not reach the document");
}

// A retained index handle is invalidated by a delete before it: rather than silently editing whatever
// now sits at the old index (the audit's stale-Delete defect), a stale handle must answer false / throw
// and make NO native call. Read live via GetElement() stays valid.
{
  // Self-contained: snapshot and restore the shared paragraph list so later sections are unaffected.
  const savedParagraphs = paragraphs.slice();
  paragraphs.length = 0;
  paragraphs.push("first", "second", "third");
  try {
    const docForStale = Api.GetDocument();
    const held = docForStale.GetElement(1); // "second", resolved against the current generation
    const beforeStale = calls.length;
    assert.strictEqual(docForStale.GetElement(0).Delete(), true, "delete the paragraph before the held handle");
    // The held handle indexed a paragraph that has now shifted to index 0; acting on it must not edit
    // whatever now sits at index 1 ("third").
    const beforeStaleWrite = calls.length;
    assert.strictEqual(held.Delete(), false, "a stale Delete answers false, no wrong-paragraph edit");
    assert.throws(() => held.AddText("X"), /stale/, "a stale AddText is refused loudly");
    // Selecting a stale handle would retarget the user's next paste onto the wrong paragraph.
    assert.throws(() => held.Select(), /stale/, "a stale Select is refused loudly");
    assert.strictEqual(calls.length, beforeStaleWrite, "a stale handle must reach the document zero times");
    assert.deepStrictEqual(paragraphs, ["second", "third"], "only the requested paragraph was deleted");
    assert.ok(calls.length > beforeStale, "the legitimate delete before it did reach the document");

    // A range derived before the delete carries the deleted generation; selecting it would resolve a
    // shifted index and edit the wrong paragraph, so it must fail closed too.
    const docForRange = Api.GetDocument();
    const rangePara = docForRange.GetElement(1); // "third"
    const heldRange = rangePara.GetRange(0, 1);
    const rangeBefore = calls.length;
    assert.strictEqual(docForRange.GetElement(0).Delete(), true, "delete the paragraph before the range owner");
    assert.throws(() => heldRange.Select(), /stale/, "a range from a stale paragraph is refused");
    assert.strictEqual(calls.length, rangeBefore + 1,
      "only the legitimate delete reached the document; the stale range Select did not");
  } finally {
    paragraphs.length = 0;
    for (const p of savedParagraphs) paragraphs.push(p);
  }
}

// GetElement validates its index before construction: a fractional index is truncated by the native
// writers (getEnd() on floor(i)) and would edit a neighbour, so it is refused up front. The upper
// bound is deliberately not enforced (GetElement(count) is upstream's "new paragraph" handle).
{
  const docIdx = Api.GetDocument();
  const count = docIdx.GetElementsCount();
  const beforeIdx = calls.length;
  assert.throws(() => docIdx.GetElement(0.5), /non-negative integer/, "a fractional index is refused");
  assert.throws(() => docIdx.GetElement(-1), /non-negative integer/, "a negative index is refused");
  assert.throws(() => docIdx.GetElement("1"), /non-negative integer/, "a non-numeric index is refused");
  assert.throws(() => docIdx.GetElement(NaN), /non-negative integer/, "NaN is refused");
  assert.strictEqual(calls.length, beforeIdx, "a refused GetElement must not reach the document");
  assert.ok(docIdx.GetElement(count) instanceof ctx.ApiParagraph,
    "GetElement(count) is a valid create-new handle, not refused");
}

const child0 = livePara.GetElement(0);
const child1 = livePara.GetElement(1);
assert.strictEqual(child0.GetClassType(), "run");
assert.strictEqual(child0.GetText(), "AB");
assert.strictEqual(child1.GetText(), "CD");
beforeRead = calls.length;
assert.strictEqual(child1.GetTextPr().GetBold(), true);
assert.strictEqual(child1.GetTextPr().GetFontSize(), 20);
assert.strictEqual(child1.GetTextPr().GetFontFamily(), "Liberation Serif");
assert.strictEqual(child1.GetTextPr().GetUnderline(), true);
assert.deepStrictEqual(calls.slice(beforeRead), [
  ["writer.getTextPr", [{ kind: "child", index: 0, child: 1 }]],
  ["writer.getTextPr", [{ kind: "child", index: 0, child: 1 }]],
  ["writer.getTextPr", [{ kind: "child", index: 0, child: 1 }]],
  ["writer.getTextPr", [{ kind: "child", index: 0, child: 1 }]]
]);
// A live run is a read handle: its setters must not silently edit the document.
assert.strictEqual(child1.GetTextPr() instanceof ctx.ApiTextPr, true);

// A mixed-format property reads as null (upstream reports it as undefined), NOT as false.
paragraphChildProps = { bold: null, italic: false, fontSize: 12, fontFamily: "Liberation Serif",
                        color: [0, 0, 0], underline: false };
const mixedPara = Api.GetDocument().GetElement(0);
assert.strictEqual(mixedPara.GetTextPr().GetBold(), null);
assert.strictEqual(mixedPara.GetTextPr().GetItalic(), false);
paragraphChildProps = null;

// The live selection reports the same shape through ApiTextRange.GetTextPr().
const liveSelection = Api.GetDocument().GetRangeBySelect();
beforeRead = calls.length;
assert.strictEqual(liveSelection.GetTextPr().GetBold(), true);
assert.strictEqual(liveSelection.GetTextPr().GetFontSize(), 20);
assert.deepStrictEqual(calls.slice(beforeRead), [
  ["writer.getTextPr", [null]],
  ["writer.getTextPr", [null]]
]);
assert.throws(() => liveSelection.GetTextPr(1), /expected no arguments/);

{
  const props = new Api.ApiParaPr();
  assert.ok(props instanceof ctx.ApiParaPr);
  for (const [suffix, value] of [
    ["Jc", "both"], ["SpacingBefore", 20], ["SpacingAfter", 240],
    ["IndLeft", 120], ["IndRight", 80], ["IndFirstLine", -40]
  ]) {
    assert.strictEqual(props["Get" + suffix](), undefined);
    assert.strictEqual(props["Set" + suffix](value), props);
    assert.strictEqual(props["Get" + suffix](), value);
  }
  assert.throws(() => props.SetJc("justify"), /invalid paragraph property/);
  assert.throws(() => props.SetSpacingAfter(Infinity), /invalid paragraph property/);

  const para = Api.GetDocument().GetElement(0);
  const before = calls.length;
  const snapshot = para.GetParaPr();
  assert.ok(snapshot instanceof Api.ApiParaPr);
  assert.strictEqual(snapshot.GetJc(), "left");
  assert.strictEqual(para.SetJc("center"), para);
  assert.strictEqual(para.SetSpacingAfter(240), para);
  snapshot.SetJc("right");
  const updated = para.GetParaPr();
  assert.notStrictEqual(updated, snapshot);
  assert.strictEqual(updated.GetJc(), "center");
  assert.strictEqual(updated.GetSpacingAfter(), 240);
  const target = { kind: "paragraph", index: 0 };
  assert.deepStrictEqual(calls.slice(before), [
    ["writer.getParaProps", [target]],
    ["writer.setParaProps", [{ target, props: { jc: "center" } }]],
    ["writer.setParaProps", [{ target, props: { spacingAfter: 240 } }]],
    ["writer.getParaProps", [target]]
  ]);
}

// Slice 35: ApiParaPr paragraph-flow members (SetSpacingLine / SetKeepNext / SetKeepLines / SetOutlineLvl).
{
  const props = new Api.ApiParaPr();
  for (const [suffix, key] of [
    ["KeepNext", "keepNext"], ["KeepLines", "keepLines"],
    ["OutlineLvl", "outlineLvl"], ["SpacingLineValue", "spacingLineValue"],
    ["SpacingLineRule", "spacingLineRule"]
  ]) {
    assert.strictEqual(props["Get" + suffix](), undefined, "fresh " + suffix + " is undefined");
  }
  assert.strictEqual(props.SetSpacingLine(240, "auto"), props);
  assert.strictEqual(props.GetSpacingLineValue(), 240);
  assert.strictEqual(props.GetSpacingLineRule(), "auto");
  assert.strictEqual(props.SetKeepNext(true).SetKeepLines(true).SetOutlineLvl(3), props);
  assert.strictEqual(props.GetKeepNext(), true);
  assert.strictEqual(props.GetKeepLines(), true);
  assert.strictEqual(props.GetOutlineLvl(), 3);
  assert.strictEqual(props.SetOutlineLvl(), props, "omitted level clears and returns this");
  assert.strictEqual(props.GetOutlineLvl(), undefined);

  // Every bad arity/type is a TypeError and issues ZERO native calls.
  const beforeBad = calls.length;
  assert.throws(() => props.SetSpacingLine(240), /invalid line spacing/);
  assert.throws(() => props.SetSpacingLine(240, "loose"), /invalid line spacing/);
  assert.throws(() => props.SetSpacingLine("240", "auto"), /invalid line spacing/);
  assert.throws(() => props.SetSpacingLine(Infinity, "auto"), /invalid line spacing/);
  assert.throws(() => props.SetKeepNext(1), /one boolean/);
  assert.throws(() => props.SetKeepLines("yes"), /one boolean/);
  assert.throws(() => props.SetOutlineLvl(0), /integer 1\.\.9/);
  assert.throws(() => props.SetOutlineLvl(10), /integer 1\.\.9/);
  assert.throws(() => props.SetOutlineLvl(2.5), /integer 1\.\.9/);
  assert.throws(() => props.SetOutlineLvl("2"), /integer 1\.\.9/);
  assert.strictEqual(calls.length, beforeBad, "bad values must not reach the document");

  // A live paragraph issues exactly one writer.setParaProps per setter, with the mapped keys.
  const para = Api.GetDocument().GetElement(0);
  const beforeLive = calls.length;
  const target = { kind: "paragraph", index: 0 };
  assert.strictEqual(para.SetSpacingLine(360, "exact"), para);
  assert.strictEqual(para.SetKeepNext(true), para);
  assert.strictEqual(para.SetKeepLines(false), para);
  assert.strictEqual(para.SetOutlineLvl(2), para);
  assert.deepStrictEqual(calls.slice(beforeLive), [
    ["writer.setParaProps", [{ target, props: { spacingLineValue: 360, spacingLineRule: "exact" } }]],
    ["writer.setParaProps", [{ target, props: { keepNext: true } }]],
    ["writer.setParaProps", [{ target, props: { keepLines: false } }]],
    ["writer.setParaProps", [{ target, props: { outlineLvl: 2 } }]]
  ]);
}

// A detached paragraph records the four members locally and carries them through Push.
{
  const styled = Api.CreateParagraph();
  styled.SetSpacingLine(240, "auto").SetKeepNext(true).SetKeepLines(true).SetOutlineLvl(1);
  styled.AddText("FLOW");
  const pr = styled.GetParaPr();
  assert.strictEqual(pr.GetSpacingLineValue(), 240);
  assert.strictEqual(pr.GetSpacingLineRule(), "auto");
  assert.strictEqual(pr.GetKeepNext(), true);
  assert.strictEqual(pr.GetKeepLines(), true);
  assert.strictEqual(pr.GetOutlineLvl(), 1);
  const beforePush = calls.length;
  assert.strictEqual(Api.GetDocument().Push(styled), true);
  assert.deepStrictEqual(calls.slice(beforePush), [[
    "writer.appendParagraph",
    [[{ text: "FLOW" }], {
      spacingLineValue: 240, spacingLineRule: "auto",
      keepNext: true, keepLines: true, outlineLvl: 1
    }, null]
  ]]);
}

// ApiParagraph paragraph-wide character properties (MLR-51). A detached paragraph records them and
// carries them through Push as the third appendParagraph argument; a live paragraph issues exactly one
// writer.setParagraphTextPr per setter, on the paragraph target.
{
  const doc2 = Api.GetDocument();
  const styled2 = Api.CreateParagraph();
  // Chained setters return the paragraph, as upstream does.
  assert.strictEqual(styled2.SetBold(true), styled2);
  assert.strictEqual(styled2.SetItalic(true), styled2);
  assert.strictEqual(styled2.SetFontSize(20), styled2);
  assert.strictEqual(styled2.SetFontFamily("Calibri"), styled2);
  assert.strictEqual(styled2.SetColor(Api.RGB(10, 20, 30)), styled2);
  assert.strictEqual(styled2.SetUnderline(true), styled2);
  assert.strictEqual(styled2.SetStrikeout(false), styled2);
  assert.strictEqual(styled2.SetDoubleStrikeout(false), styled2);
  assert.strictEqual(styled2.SetCaps(true), styled2);
  assert.strictEqual(styled2.SetSmallCaps(false), styled2);
  assert.strictEqual(styled2.SetSpacing(240), styled2);
  styled2.AddText("PARA");
  const beforeCharPush = calls.length;
  assert.strictEqual(doc2.Push(styled2), true);
  assert.deepStrictEqual(calls.slice(beforeCharPush), [[
    "writer.appendParagraph",
    [[{ text: "PARA" }], null, {
      bold: true, italic: true, fontSize: 20, fontFamily: "Calibri", color: [10, 20, 30],
      underline: true, strikeout: false, doubleStrikeout: false, caps: true, smallCaps: false,
      spacing: 240
    }]
  ]], "a detached paragraph's character properties ride the Push as charProps");

  // A live paragraph writes natively: one call per setter, targeting that paragraph.
  const live = doc2.GetElement(0);
  const beforeLive = calls.length;
  live.SetBold(true);
  live.SetColor(null);
  live.SetSpacing(null);
  assert.deepStrictEqual(calls.slice(beforeLive), [
    ["writer.setParagraphTextPr", [{ kind: "paragraph", index: 0 }, { bold: true }]],
    ["writer.setParagraphTextPr", [{ kind: "paragraph", index: 0 }, { color: null }]],
    ["writer.setParagraphTextPr", [{ kind: "paragraph", index: 0 }, { spacing: null }]]
  ]);

  // A setter the paragraph cannot validate throws ApiTextPr's own TypeError with ZERO native calls.
  const beforeBad = calls.length;
  assert.throws(() => live.SetBold("yes"), /SetBold: expected one boolean/);
  assert.throws(() => live.SetFontSize(0), /SetFontSize: expected a finite size in points/);
  assert.throws(() => live.SetColor("red"), /SetColor: expected an ApiColor or null/);
  assert.throws(() => live.SetSpacing("wide"), /SetSpacing: expected one finite number of twips or null/);
  assert.strictEqual(calls.length, beforeBad, "a refused paragraph setter must not reach the document");

  // ApiParagraph.SetTextPr(ApiTextPr): the bulk form of the setters. It returns a boolean (upstream
  // returns false, never throws, for a wrong argument) and applies the whole Pr paragraph-wide.
  const beforeBulk = calls.length;
  assert.strictEqual(live.SetTextPr(Api.CreateTextPr().SetBold(true).SetFontSize(20)
    .SetColor(Api.RGB(10, 20, 30))), true);
  assert.deepStrictEqual(calls.slice(beforeBulk), [[
    "writer.setParagraphTextPr",
    [{ kind: "paragraph", index: 0 }, { bold: true, fontSize: 20, color: [10, 20, 30] }]
  ]], "SetTextPr forwards the whole Pr to the paragraph-wide op");
  assert.strictEqual(live.SetTextPr(Api.CreateTextPr()), true,
    "an empty Pr is a no-op that still returns true");
  assert.strictEqual(calls.length, beforeBulk + 1, "an empty Pr issues no native call");
  assert.strictEqual(live.SetTextPr({}), false, "a non-ApiTextPr returns false");
  assert.strictEqual(live.SetTextPr(), false, "a missing argument returns false");
  assert.strictEqual(calls.length, beforeBulk + 1, "a refused SetTextPr must not reach the document");

  // A detached paragraph records SetTextPr's properties; Push carries them (same as the setters).
  const bulk = Api.CreateParagraph();
  assert.strictEqual(bulk.SetTextPr(Api.CreateTextPr().SetItalic(true)), true);
  bulk.AddText("BULK");
  const beforeBulkPush = calls.length;
  assert.strictEqual(doc2.Push(bulk), true);
  assert.deepStrictEqual(calls.slice(beforeBulkPush), [[
    "writer.appendParagraph", [[{ text: "BULK" }], null, { italic: true }]
  ]], "a detached SetTextPr rides the Push as charProps");

  // A live snapshot Pr round-trips its resolved values: GetTextPr() -> SetTextPr() re-applies them.
  // paragraphChildProps is what the fake writer.getTextPr reports for a paragraph target.
  const savedChildProps = paragraphChildProps;
  paragraphChildProps = { bold: true, fontSize: 20, color: [10, 20, 30], spacing: null };
  const snap = live.GetTextPr();
  const beforeSnap = calls.length;
  assert.strictEqual(live.SetTextPr(snap), true);
  assert.deepStrictEqual(calls.slice(beforeSnap), [[
    "writer.setParagraphTextPr",
    [{ kind: "paragraph", index: 0 }, { bold: true, fontSize: 20, color: [10, 20, 30] }]
  ]], "a snapshot Pr resolves its live values (colour as a triple; null spacing cleared to a skip)");
  paragraphChildProps = savedChildProps;
}

// ApiParaPr/ApiParagraph.SetStyle (MLR-52). A detached paragraph records the style in the SAME bag the
// six MLR-42 properties use and ApiDocument.Push forwards it as paraProps; a live paragraph issues exactly
// one writer.setParaProps carrying {style}. Validation is ApiParaPr.SetStyle's single owner.
{
  const doc = Api.GetDocument();
  const heading = new Api.ApiStyle("Heading 1", "paragraph");

  // One detached SetStyle(ApiStyle) call issues exactly ONE appendParagraph with props:{style:"Heading 1"}.
  const styledPara = Api.CreateParagraph();
  assert.strictEqual(styledPara.SetStyle(heading), styledPara, "SetStyle returns the paragraph");
  styledPara.AddText("STYLED");
  const beforeStylePush = calls.length;
  assert.strictEqual(doc.Push(styledPara), true);
  assert.deepStrictEqual(calls.slice(beforeStylePush), [[
    "writer.appendParagraph", [[{ text: "STYLED" }], { style: "Heading 1" }, null]
  ]], "a detached SetStyle rides the Push as paraProps.style");

  // The direct ApiParaPr form (cvbuilder via GetParaPr) records on the paragraph's own Pr bag.
  const viaPr = Api.CreateParagraph();
  assert.strictEqual(viaPr.GetParaPr().SetStyle(heading), viaPr.GetParaPr(),
    "ApiParaPr.SetStyle returns the Pr");
  viaPr.AddText("PR");
  const beforePrPush = calls.length;
  assert.strictEqual(doc.Push(viaPr), true);
  assert.deepStrictEqual(calls.slice(beforePrPush), [[
    "writer.appendParagraph", [[{ text: "PR" }], { style: "Heading 1" }, null]
  ]], "ApiParaPr.SetStyle stores the same bag Push forwards");

  // A non-empty string name is accepted as the style name.
  const byName = Api.CreateParagraph();
  assert.strictEqual(byName.SetStyle("Heading 2"), byName);
  byName.AddText("NAME");
  const beforeNamePush = calls.length;
  assert.strictEqual(doc.Push(byName), true);
  assert.deepStrictEqual(calls.slice(beforeNamePush), [[
    "writer.appendParagraph", [[{ text: "NAME" }], { style: "Heading 2" }, null]
  ]], "a string style name is written verbatim");

  // null / undefined both clear the style to "" (no throw).
  const cleared = Api.CreateParagraph();
  assert.strictEqual(cleared.SetStyle(null), cleared);
  assert.strictEqual(cleared.GetParaPr()._props.style, "");
  assert.strictEqual(cleared.SetStyle(), cleared);
  assert.strictEqual(cleared.GetParaPr()._props.style, "");
  cleared.AddText("CLEAR");
  const beforeClearPush = calls.length;
  assert.strictEqual(doc.Push(cleared), true);
  assert.deepStrictEqual(calls.slice(beforeClearPush), [[
    "writer.appendParagraph", [[{ text: "CLEAR" }], { style: "" }, null]
  ]], "null/absent clears the style to an empty name");

  // A live paragraph issues exactly one writer.setParaProps with {style} on the paragraph target.
  const live = doc.GetElement(0);
  const target = { kind: "paragraph", index: 0 };
  const beforeLiveStyle = calls.length;
  assert.strictEqual(live.SetStyle(heading), live);
  assert.deepStrictEqual(calls.slice(beforeLiveStyle), [
    ["writer.setParaProps", [{ target: target, props: { style: "Heading 1" } }]]
  ], "a live SetStyle is one setParaProps carrying {style}");

  // The shim runs inside the vm context, so a thrown TypeError is the context's own realm (not Node's);
  // assert the error NAME is TypeError and the message, which is realm-independent.
  const isTypeError = (re) => (err) => err && err.name === "TypeError" && re.test(err.message);

  // A non-paragraph ApiStyle throws TypeError with ZERO native calls. Get a live Pr first: a live
  // GetParaPr() issues its own writer.getParaProps, so read it before counting "bad" calls.
  const runStyle = new Api.ApiStyle("Strong", "run");
  const livePr = live.GetParaPr();
  const beforeBad = calls.length;
  assert.throws(() => live.SetStyle(runStyle), isTypeError(/paragraph style/));
  assert.throws(() => Api.CreateParagraph().SetStyle(runStyle), isTypeError(/paragraph style/));
  assert.strictEqual(calls.length, beforeBad, "a non-paragraph style must not reach the document");

  // A wrong arity (two arguments) throws TypeError with ZERO native calls; SetStyle() with no argument
  // is a valid clear (upstream undefined => remove), so only >1 argument is an arity error.
  assert.throws(() => live.SetStyle(heading, "extra"), isTypeError(/expected one style/));
  assert.throws(() => livePr.SetStyle(heading, "extra"), isTypeError(/expected one style/));
  assert.strictEqual(calls.length, beforeBad, "a wrong-arity SetStyle must not reach the document");

  // Any other type (number, plain object, empty string) throws TypeError, zero native calls.
  assert.throws(() => Api.CreateParagraph().SetStyle(5), isTypeError(/expected a paragraph style/));
  assert.throws(() => Api.CreateParagraph().SetStyle({}), isTypeError(/expected a paragraph style/));
  assert.throws(() => Api.CreateParagraph().SetStyle(""), isTypeError(/expected a paragraph style/));
  assert.strictEqual(calls.length, beforeBad, "a wrong-type SetStyle must not reach the document");
}

// ApiParaPr/ApiParagraph.SetTabs (MLR-54). Upstream returns FALSE (never throws) on a shape mismatch;
// positions are twips and values are left|center|right|decimal. The array rides the SAME paraProps bag as
// the MLR-42 properties, so a detached Push forwards it and a live call is ONE writer.setParaProps.
{
  const doc = Api.GetDocument();
  const isTypeError = (re) => (err) => err && err.name === "TypeError" && re.test(err.message);

  // Detached: TWO stops survive Push as exactly one appendParagraph with paraProps.tabStops.
  const tabsPara = Api.CreateParagraph();
  assert.strictEqual(tabsPara.SetTabs([4320, 7200], ["center", "right"]), tabsPara,
    "ApiParagraph.SetTabs returns the paragraph on success");
  tabsPara.AddTabStop();
  tabsPara.AddText("Bibliography");
  tabsPara.AddLineBreak();
  tabsPara.AddText("entry");
  const beforeTabsPush = calls.length;
  assert.strictEqual(doc.Push(tabsPara), true);
  assert.deepStrictEqual(calls.slice(beforeTabsPush), [[
    "writer.appendParagraph",
    [[{ tab: true }, { text: "Bibliography" }, { lineBreak: true }, { text: "entry" }],
      { tabStops: [{ pos: 4320, val: "center" }, { pos: 7200, val: "right" }] }, null]
  ]], "detached SetTabs rides the Push as paraProps.tabStops");

  // The ApiParaPr form (GetParaPr) records on the paragraph's own bag; GetTabs round-trips it in twips.
  const viaPr = Api.CreateParagraph();
  assert.strictEqual(viaPr.GetParaPr().SetTabs([100], ["left"]), true,
    "ApiParaPr.SetTabs returns true (upstream)");
  // The shim runs in the vm context, so its objects are a different realm; compare by JSON.
  assert.strictEqual(JSON.stringify(viaPr.GetParaPr().GetTabs()), JSON.stringify([{ Pos: 100, Val: "left" }]),
    "GetTabs reads the bag back as [{Pos,Val}]");
  assert.strictEqual(JSON.stringify(viaPr.GetTabs()), JSON.stringify([{ Pos: 100, Val: "left" }]),
    "ApiParagraph.GetTabs forwards to the same bag");
  viaPr.AddText("PR");
  const beforePrTabsPush = calls.length;
  assert.strictEqual(doc.Push(viaPr), true);
  assert.deepStrictEqual(calls.slice(beforePrTabsPush), [[
    "writer.appendParagraph", [[{ text: "PR" }], { tabStops: [{ pos: 100, val: "left" }] }, null]
  ]], "ApiParaPr.SetTabs stores the same bag Push forwards");

  // A detached GetTabs with no stops answers [] (upstream GetEffectiveParaPr with no Tabs).
  assert.strictEqual(JSON.stringify(Api.CreateParagraph().GetTabs()), "[]", "an unset bag answers []");

  // Live: exactly ONE writer.setParaProps carrying {tabStops}.
  const liveTabs = doc.GetElement(0);
  const tabTarget = { kind: "paragraph", index: 0 };
  const beforeLiveTabs = calls.length;
  assert.strictEqual(liveTabs.SetTabs([4320, 7200], ["center", "right"]), liveTabs,
    "live SetTabs returns the paragraph");
  assert.deepStrictEqual(calls.slice(beforeLiveTabs), [
    ["writer.setParaProps", [{ target: tabTarget,
      props: { tabStops: [{ pos: 4320, val: "center" }, { pos: 7200, val: "right" }] } }]]
  ], "a live SetTabs is one setParaProps carrying {tabStops}");
  // A live GetParaPr().GetTabs() reads the snapshot the native side reports (fake keeps setParaProps).
  assert.strictEqual(JSON.stringify(liveTabs.GetParaPr().GetTabs()),
    JSON.stringify([{ Pos: 4320, Val: "center" }, { Pos: 7200, Val: "right" }]),
    "a live GetTabs reads the tabStops the document reports");

  // Shape mismatches answer false with ZERO native calls (upstream contract, not a throw).
  const beforeShape = calls.length;
  assert.strictEqual(liveTabs.SetTabs([1], ["left", "right"]), false,
    "unequal-length arrays answer false");
  assert.strictEqual(liveTabs.SetTabs("x", ["left"]), false, "a non-array position answers false");
  assert.strictEqual(Api.CreateParagraph().SetTabs([1], ["left", "right"]), false);
  assert.strictEqual(calls.length, beforeShape, "a shape mismatch must not reach the document");

  // A per-element type/name error is a TypeError with ZERO native calls.
  assert.throws(() => liveTabs.SetTabs([1], ["bogus"]), isTypeError(/left, center, right or decimal/));
  assert.throws(() => liveTabs.SetTabs(["1"], ["left"]), isTypeError(/finite numbers/));
  assert.throws(() => Api.CreateParagraph().SetTabs([NaN], ["left"]), isTypeError(/finite numbers/));
  assert.throws(() => Api.CreateParagraph().SetTabs([1], ["num"]), isTypeError(/decimal/),
    "the num alignment is not modelled and must throw, not be dropped");
  assert.strictEqual(calls.length, beforeShape, "a bad element must not reach the document");

  // The smallest valid call succeeds. The ApiParagraph form returns `this` (like the MLR-42 setters and
  // SetStyle); only the bare ApiParaPr.SetTabs returns the upstream boolean `true`.
  const smallest = Api.CreateParagraph();
  assert.strictEqual(smallest.SetTabs([100], ["left"]), smallest,
    "ApiParagraph.SetTabs returns the paragraph; ApiParaPr.SetTabs returns true (asserted above)");
}

// A detached paragraph has no live mark: it answers an empty snapshot, never a document value.
const detachedPara = Api.CreateParagraph();
beforeRead = calls.length;
assert.strictEqual(detachedPara.GetTextPr().GetBold(), false);
assert.strictEqual(detachedPara.GetTextPr().GetFontSize(), 0);
assert.strictEqual(calls.length, beforeRead, "a detached paragraph must not reach the document");
// ... and its children are the parts it holds.
const detachedRun = Api.CreateRun().SetBold(true).AddText("XY");
detachedPara.AddElement(detachedRun);
assert.strictEqual(detachedPara.GetElementsCount(), 1);
assert.strictEqual(detachedPara.GetElement(0), detachedRun);

// Detached RemoveElement/RemoveAllElements: local, and they keep one empty part (upstream CorrectContent)
// so the paragraph never becomes a zero-element object.
{
  const p = Api.CreateParagraph();
  p.AddText("AA").AddText("BB");
  assert.strictEqual(p.GetElementsCount(), 2);
  assert.strictEqual(p.RemoveElement(0), true);
  assert.strictEqual(p.GetText(), "BB");
  assert.strictEqual(p.RemoveElement(0), true);
  assert.strictEqual(p.GetElementsCount(), 1, "the last removal leaves one empty part");
  assert.strictEqual(p.GetText(), "");
  assert.strictEqual(p.RemoveElement(0), true);
  p.AddText("CC");
  assert.strictEqual(p.RemoveAllElements(), true);
  assert.strictEqual(p.GetText(), "");
  assert.strictEqual(p.GetElementsCount(), 1, "RemoveAllElements leaves one empty part");
}
writerSession = false;

// --- Slice 40: ApiParagraph/AddElement tab and line-break segments (MLR-53). --------------------
// Tab = a literal tab segment, soft line break = {lineBreak:true}; both are real Writer characters.
writerSession = true;
{
  const doc = Api.GetDocument();
  // A detached paragraph AddText/AddTabStop/AddText/AddLineBreak/AddText pushes as ONE appendParagraph
  // whose segment array interleaves the text and the two control segments in call order.
  const mixed = Api.CreateParagraph();
  mixed.AddText("A").AddTabStop().AddText("B").AddLineBreak().AddText("C");
  assert.strictEqual(mixed.GetText(), "A\tB\nC", "detached GetText shows the tab and line break");
  const beforePush = calls.length;
  assert.strictEqual(doc.Push(mixed), true);
  assert.deepStrictEqual(calls.slice(beforePush), [[
    "writer.appendParagraph",
    [[{ text: "A" }, { tab: true }, { text: "B" }, { lineBreak: true }, { text: "C" }], null, null]
  ]], "a detached paragraph's tab/line-break parts push as control segments");

  // The same shape via InsertContent rides writer.insertRuns (not the plain-string fast path).
  const viaInsert = Api.CreateParagraph();
  viaInsert.AddText("A").AddTabStop().AddText("B").AddLineBreak().AddText("C");
  const beforeInsert = calls.length;
  Api.GetDocument().InsertContent([viaInsert]);
  assert.deepStrictEqual(calls.slice(beforeInsert), [[
    "writer.insertRuns",
    [[{ text: "A" }, { tab: true }, { text: "B" }, { lineBreak: true }, { text: "C" }]]
  ]], "InsertContent serialises the control segments too");

  // A plain-text-only paragraph still uses the single-string fast path (no behaviour change).
  const plainTabFree = Api.CreateParagraph().AddText("just text");
  const beforePlain = calls.length;
  Api.GetDocument().InsertContent([plainTabFree]);
  assert.deepStrictEqual(calls.slice(beforePlain), [["writer.insertText", ["just text"]]]);

  // MLR-55: a detached paragraph's paragraph properties ride InsertContent as the 2nd argument so they
  // land on the paragraph that holds the inserted text (easybib SetTabs flow). easybib's exact shape.
  const tabsPara = Api.CreateParagraph();
  tabsPara.SetTabs([4320, 7200], ["center", "right"]);
  tabsPara.AddTabStop().AddText("Bibliography").AddLineBreak().AddText("entry");
  const beforeTabs = calls.length;
  assert.strictEqual(Api.GetDocument().InsertContent([tabsPara]), true);
  assert.deepStrictEqual(calls.slice(beforeTabs), [[
    "writer.insertRuns",
    [
      [{ tab: true }, { text: "Bibliography" }, { lineBreak: true }, { text: "entry" }],
      { tabStops: [{ pos: 4320, val: "center" }, { pos: 7200, val: "right" }] },
      null
    ]
  ]], "InsertContent carries the detached paragraph's tab stops (MLR-55)");
  // Paragraph-wide character properties ride the same call as the 3rd argument.
  const charPara = Api.CreateParagraph();
  charPara.SetBold(true).AddText("BOLD");
  const beforeChar = calls.length;
  Api.GetDocument().InsertContent([charPara]);
  assert.deepStrictEqual(calls.slice(beforeChar), [[
    "writer.insertRuns",
    [[{ text: "BOLD" }], null, { bold: true }]
  ]], "InsertContent carries paragraph-wide character properties (MLR-55)");

  // A live paragraph AddTabStop issues exactly ONE writer.insertRunAt with [index, null, [{tab:true}]].
  const liveTab = Api.GetDocument().GetElement(0);
  const beforeLive = calls.length;
  assert.strictEqual(liveTab.AddTabStop(), liveTab, "live AddTabStop returns the paragraph (MLR-53)");
  assert.deepStrictEqual(calls.slice(beforeLive), [
    ["writer.insertRunAt", [0, null, [{ tab: true }]]]
  ], "a live AddTabStop is one insertRunAt with a tab segment");
  const beforeLiveBreak = calls.length;
  assert.strictEqual(liveTab.AddLineBreak(), liveTab);
  assert.deepStrictEqual(calls.slice(beforeLiveBreak), [
    ["writer.insertRunAt", [0, null, [{ lineBreak: true }]]]
  ], "a live AddLineBreak is one insertRunAt with a line-break segment");

  // Arity guards: one argument throws TypeError with ZERO native calls.
  const beforeArity = calls.length;
  assert.throws(() => liveTab.AddTabStop(1), (e) => e && e.name === "TypeError");
  assert.throws(() => liveTab.AddLineBreak(1), (e) => e && e.name === "TypeError");
  assert.throws(() => Api.CreateParagraph().AddTabStop(1), (e) => e && e.name === "TypeError");
  assert.strictEqual(calls.length, beforeArity, "a wrong-arity AddTabStop/AddLineBreak must not reach native");

  // ApiRun.AddTabStop: the mendeley shape (CreateRun().AddText(n).AddTabStop()) survives AddElement by
  // emitting a tab segment right AFTER the run's text segment (run returns true, like upstream).
  const para = Api.CreateParagraph();
  const margin = Api.CreateRun();
  margin.AddText("1");
  assert.strictEqual(margin.AddTabStop(), true, "ApiRun.AddTabStop returns true (upstream)");
  assert.strictEqual(para.AddElement(margin), true);
  para.AddLineBreak();
  const beforeRunPush = calls.length;
  doc.Push(para);
  assert.deepStrictEqual(calls.slice(beforeRunPush), [[
    "writer.appendParagraph",
    [[{ text: "1", props: {} }, { tab: true }, { lineBreak: true }], null, null]
  ]], "a run's trailing tab survives AddElement as a control segment after its text");
  // ApiRun.AddLineBreak likewise.
  const para2 = Api.CreateParagraph();
  const r2 = Api.CreateRun().AddText("x");
  assert.strictEqual(r2.AddLineBreak(), true);
  para2.AddElement(r2);
  const beforeRun2 = calls.length;
  doc.Push(para2);
  assert.deepStrictEqual(calls.slice(beforeRun2), [[
    "writer.appendParagraph", [[{ text: "x", props: {} }, { lineBreak: true }], null, null]
  ]]);
  // Arity guards on the run form too.
  const beforeRunArity = calls.length;
  assert.throws(() => Api.CreateRun().AddTabStop(1), (e) => e && e.name === "TypeError");
  assert.strictEqual(calls.length, beforeRunArity);
}
writerSession = false;

// ---- ApiStyle (MLR-49) -------------------------------------------------------------------------
{
  const doc = Api.GetDocument();
  // Missing style -> null (upstream), not a handle that fails later.
  assert.strictEqual(doc.GetStyle("No Such Style"), null);

  // GetStyle returns a handle carrying the family the native lookup reported.
  const heading = doc.GetStyle("Heading 1");
  assert.ok(heading instanceof Api.ApiStyle);
  assert.strictEqual(heading.GetClassType(), "style");
  assert.strictEqual(heading.GetName(), "Heading 1");
  assert.strictEqual(heading.GetType(), "paragraph");

  // CreateStyle is idempotent: an existing name keeps its original family and adds no second entry.
  let beforeCreate = calls.length;
  const again = doc.CreateStyle("Heading 1", "paragraph");
  assert.strictEqual(again.GetName(), "Heading 1");
  assert.strictEqual(again.GetType(), "paragraph");
  assert.deepStrictEqual(calls[beforeCreate], ["writer.createStyle", [{ name: "Heading 1", type: "paragraph" }]]);
  // A new style is created as requested.
  const custom = doc.CreateStyle("CV Heading", "paragraph");
  assert.strictEqual(custom.GetType(), "paragraph");
  assert.strictEqual(doc.GetStyle("CV Heading").GetName(), "CV Heading");

  // CreateStyle rejects an unsupported family before any native call (no silent table/numbering model).
  let beforeReject = calls.length;
  assert.throws(() => doc.CreateStyle("T", "table"), /paragraph.*or.*run/);
  assert.throws(() => doc.CreateStyle("", "paragraph"), /nonempty style name/);
  assert.strictEqual(calls.length, beforeReject, "a rejected type must not reach the document");

  // GetTextPr is a live write-through bag: setting a property edits the style itself.
  const textPr = custom.GetTextPr();
  textPr.SetBold(true);
  textPr.SetColor(10, 20, 30);
  assert.strictEqual(custom.GetTextPr().GetBold(), true, "style GetTextPr reads the stored value back");
  assert.deepStrictEqual(custom.GetTextPr()._snapshot.color, [10, 20, 30]);
  // GetParaPr likewise writes the style, and the paragraph-flow members ride the same bag.
  const paraPr = custom.GetParaPr();
  paraPr.SetJc("center");
  paraPr.SetSpacingLine(360, "exact");
  assert.strictEqual(custom.GetParaPr().GetJc(), "center");
  assert.strictEqual(custom.GetParaPr().GetSpacingLineValue(), 360);

  // SetTextPr / SetParaPr accept one property object of the right type and write it natively.
  const direct = doc.CreateStyle("Direct", "run");
  beforeCreate = calls.length;
  assert.strictEqual(direct.SetTextPr(Api.CreateTextPr().SetItalic(true)).GetName(), "Direct");
  assert.deepStrictEqual(calls[beforeCreate][0], "writer.setStyleProps");
  assert.strictEqual(calls[beforeCreate][1][0].name, "Direct");
  assert.throws(() => direct.SetTextPr({}), /expected one ApiTextPr/);
  assert.throws(() => direct.SetParaPr({}), /expected one ApiParaPr/);

  // SetBasedOn: a non-style or a mismatched family returns false (upstream contract), never a native call.
  beforeReject = calls.length;
  assert.strictEqual(custom.SetBasedOn({}), false);
  assert.strictEqual(custom.SetBasedOn(direct), false, "a run style cannot parent a paragraph style");
  assert.strictEqual(calls.length, beforeReject, "rejected SetBasedOn must not reach the document");
  // A matching parent resolves natively and returns true.
  assert.strictEqual(custom.SetBasedOn(heading), true);
  assert.strictEqual(styles["CV Heading"].basedOn, "Heading 1");
}

// ApiDocument.Search(sText, isMatchCase) (word/apiBuilder.js:9151) returns one live range per hit.
// The case-insensitive search over the fake corpus answers three hits ("Alpha","Alpha","alpha").
{
  let beforeCreate = calls.length;
  let beforeReject = calls.length;
  const doc2 = Api.GetDocument();
  beginCommand();
  const hits = doc2.Search("Alpha", false);
  assert.strictEqual(hits.length, 3, "Search must return one range per hit");
  assert.strictEqual(hits[0].GetClassType(), "range");
  assert.strictEqual(hits[0].GetText(), "Alpha", "a hit range reads its own text back");
  assert.strictEqual(hits[2].GetText(), "alpha", "hits keep document order");

  // isMatchCase defaults to false (upstream) and true narrows the corpus to the two exact hits.
  assert.strictEqual(doc2.Search("Alpha").length, 3, "isMatchCase defaults to false");
  assert.strictEqual(doc2.Search("Alpha", true).length, 2, "matchCase true narrows the hits");

  // SetColor on a hit goes through the one character-property owner and addresses the hit by its id.
  beforeCreate = calls.length;
  hits[0].SetColor(0xEE, 0x33, 0x22, false);
  assert.strictEqual(calls[beforeCreate][0], "writer.searchHitSetTextPr");
  assert.strictEqual(calls[beforeCreate][1][0], 0, "the first hit has id 0");
  assert.deepStrictEqual(calls[beforeCreate][1][2], { color: [0xEE, 0x33, 0x22] });
  hits[2].SetColor(0xEE, 0x33, 0x22, false);
  assert.strictEqual(calls[calls.length - 1][1][0], 2, "the third hit has id 2");

  // SetTextPr accepts one ApiTextPr and writes the same owner.
  beforeCreate = calls.length;
  hits[1].SetTextPr(Api.CreateTextPr().SetBold(true));
  assert.strictEqual(calls[beforeCreate][0], "writer.searchHitSetTextPr");
  assert.deepStrictEqual(calls[beforeCreate][1][2], { bold: true });
  assert.throws(() => hits[1].SetTextPr({}), /expected one ApiTextPr/);

  // Refusals happen before any native call: a non-string, an empty string, a non-boolean flag.
  beforeReject = calls.length;
  assert.throws(() => doc2.Search(""), /expected a nonempty search string/);
  assert.throws(() => doc2.Search(42), /expected a nonempty search string/);
  assert.throws(() => doc2.Search("Alpha", "yes"), /isMatchCase must be a boolean/);
  assert.strictEqual(calls.length, beforeReject, "a refused Search must not reach the document");
  // A hit range refuses a wrong-typed colour the same way ApiTextPr does.
  beforeReject = calls.length;
  assert.throws(() => hits[0].SetColor(256, 0, 0, false), /RangeError|color/i);
  assert.strictEqual(calls.length, beforeReject, "a refused SetColor must not reach the document");

  // Ids NEVER recycle: a later search APPENDS its hits, so the saved handle keeps naming its own word
  // instead of being redirected to the new corpus (the bare-index aliasing defect).
  const second = doc2.Search("Alpha", true);
  assert.strictEqual(second.length, 2, "the second search returns its own hits");
  assert.strictEqual(second[0].GetText(), "Alpha");
  assert.strictEqual(hits[0].GetText(), "Alpha", "the saved hit still reads its own text");
  beforeCreate = calls.length;
  second[1].SetColor(0xEE, 0x33, 0x22, false);
  // The four searches above appended 3+3+2 hits, so this one owns ids 8 and 9.
  assert.strictEqual(calls[beforeCreate][1][0], 9, "the second search's ids continue after the first");

  // A handle saved in an EARLIER command is rejected: its generation no longer matches.
  beginCommand();
  beforeReject = calls.length;
  assert.throws(() => hits[0].GetText(), /previous command/,
                "a hit handle from an earlier command must be refused");
  assert.throws(() => hits[0].SetColor(0xEE, 0x33, 0x22, false), /previous command/,
                "a stale hit handle must not format anything");
  assert.strictEqual(calls.length, beforeReject + 2, "the stale handle reached the native side and was refused");
}

// ApiParagraph.GetRange + ApiDocument.InsertTextForm / ApiTextForm (MLR-67). These cover the shim
// contract only; the native effect is proven by tests/test_writer_text_form.py against real Writer.
{
  writerSession = true;
  const doc3 = Api.GetDocument();
  beginCommand();
  const para = doc3.GetElement(0);
  const range = para.GetRange(1, 3);
  assert.strictEqual(range.GetClassType(), "range");
  // GetText resolves the paragraph + offsets natively on every call.
  let before = calls.length;
  assert.strictEqual(range.GetText(), "ir"); // fake paragraph 0 is "first"
  assert.deepStrictEqual(calls[before], ["writer.paragraphRangeText", [0, 1, 3]]);
  // Select moves the live selection natively; adds no Undo.
  before = calls.length;
  assert.strictEqual(range.Select(), true);
  assert.deepStrictEqual(calls[before], ["writer.rangeSelect", [0, 1, 3]]);
  // GetRange argument validation happens in the shim before any native call.
  const beforeReject2 = calls.length;
  assert.throws(() => para.GetRange(3, 1), /start <= end/);
  assert.throws(() => para.GetRange(-1, 2), /non-negative integer/);
  assert.throws(() => para.GetRange(1.5, 2), /integer offsets/);
  assert.throws(() => para.GetRange(0), /two non-negative integer offsets/);
  assert.strictEqual(calls.length, beforeReject2, "a refused GetRange must not reach the document");

  // InsertTextForm returns an ApiTextForm; its setters/getters address the control by id + generation.
  before = calls.length;
  const form = doc3.InsertTextForm({ placeholderFromSelection: false, keepSelectedTextInForm: false });
  assert.deepStrictEqual(calls[before], ["writer.insertTextForm",
    [{ placeholderFromSelection: false, keepSelectedTextInForm: false }]]);
  assert.strictEqual(form.GetClassType(), "textForm");
  assert.strictEqual(form.SetPlaceholderText("{world}"), true);
  assert.deepStrictEqual(calls[calls.length - 1][0], "writer.textFormSetPlaceholder");
  assert.strictEqual(form.GetPlaceholderText(), "{world}");
  assert.strictEqual(form.SetFormKey("WORLDKEY"), true);
  assert.strictEqual(form.GetFormKey(), "WORLDKEY");
  // Upstream-contract refusals: empty/non-string placeholder or key return false, no native call.
  const beforeReject3 = calls.length;
  assert.strictEqual(form.SetPlaceholderText(""), false);
  assert.strictEqual(form.SetPlaceholderText(5), false);
  assert.strictEqual(form.SetFormKey(42), false);
  assert.strictEqual(calls.length, beforeReject3, "a refused form setter must not reach the document");
  assert.throws(() => doc3.InsertTextForm({ placeholderFromSelection: "yes" }), /must be a boolean/);
  assert.throws(() => doc3.InsertTextForm([]), /expected one properties object/);
  assert.throws(() => doc3.InsertTextForm(), /expected one properties object/);
  writerSession = false;
}

// Slice 58: Writer paragraph handles fail closed across a command boundary and after in-command
// structural edits. The shim IIFE returns a rotator; CommandEngine calls it once per command. These
// run in the SAME vm realm to model the cached QuickJS context (a fresh realm would hide the bug).
{
  const rotator = ctx.rotateWriterEpoch;
  assert.strictEqual(typeof rotator, "function",
    "the shim must expose the private handle rotator to the command runner");
  assert.strictEqual(ctx.Api.rotateWriterEpoch, undefined,
    "the rotator must not be visible on the plugin-facing Api object");
  assert.strictEqual(ctx.rotateWriterEpoch, rotator, "it is returned, not a random global");

  // --- cross-command: a handle saved in an earlier command must not edit the new one's paragraphs.
  writerSession = true;
  const savedParas = paragraphs.slice();
  paragraphs.length = 0;
  paragraphs.push("ALPHA", "BRAVO", "CHARLIE");
  try {
    rotator();
    const docX = Api.GetDocument();
    const held = docX.GetElement(1); // BRAVO under this generation
    const heldRange = held.GetRange(0, 2);
    // A NEW command: the runner rotates the epoch before the body runs. An external edit then moves
    // the paragraphs (here index 1 is now "CHARLIE"), so acting on the retained handle would hit it.
    rotator();
    paragraphs.splice(0, 1); // drop ALPHA -> ["BRAVO","CHARLIE"]? no: seed "ALPHA" removed, index 1 == "CHARLIE"
    paragraphs.splice(0, 0, "ALPHA"); // keep list length stable; ordinal 1 still names what the plugin saw
    paragraphs[1] = "MOVED"; // simulate a different paragraph now owning ordinal 1
    const before = calls.length;
    assert.strictEqual(held.Delete(), false, "a cross-command stale Delete answers false");
    assert.throws(() => held.AddText("X"), /stale/, "a cross-command stale AddText is refused");
    assert.throws(() => heldRange.Select(), /stale/, "a cross-command stale range Select is refused");
    assert.strictEqual(calls.length, before, "a stale handle must reach the document zero times");

    // A handle acquired in the CURRENT command is valid and writes the expected paragraph.
    const fresh = docX.GetElement(1);
    fresh.AddText("!");
    assert.strictEqual(paragraphs[1], "MOVED!", "a fresh handle in the current command writes the right paragraph");
  } finally {
    paragraphs.length = 0;
    for (const p of savedParas) paragraphs.push(p);
  }

  // --- intra-command structural writers invalidate retained handles (conservative, after success).
  const savedParas2 = paragraphs.slice();
  paragraphs.length = 0;
  paragraphs.push("one", "two", "three");
  try {
    rotator();
    const docY = Api.GetDocument();
    const heldY = docY.GetElement(1); // "two"
    const form = docY.InsertTextForm({ placeholderFromSelection: false, keepSelectedTextInForm: false });
    assert.strictEqual(form.GetClassType(), "textForm");
    const before = calls.length;
    assert.strictEqual(heldY.Delete(), false, "InsertTextForm invalidates a held handle (Delete false)");
    assert.throws(() => heldY.AddText("Z"), /stale/, "InsertTextForm invalidates held handles (AddText refused)");
    assert.strictEqual(calls.length, before, "no native call from the invalidated handle");
    // A fresh handle still works after the form insertion.
    docY.GetElement(2).AddText("-ok");
    assert.strictEqual(paragraphs[2], "three-ok", "a fresh handle after a form write is usable");

    // A REFUSED InsertTextForm must NOT invalidate handles: the writer-text-form fixture retains a
    // range across a refused call and then uses it. This is the compatibility control. A bad flag is
    // rejected in the shim BEFORE any native call, so the epoch must not move.
    const heldZ = docY.GetElement(0);
    const refused = (() => {
      try { docY.InsertTextForm({ placeholderFromSelection: "yes", keepSelectedTextInForm: false }); return false; }
      catch (e) { return true; }
    })();
    assert.ok(refused, "a non-boolean placeholderFromSelection must throw");
    heldZ.AddText("+"); // must not throw: the refused form did not bump the epoch
    assert.strictEqual(paragraphs[0], "one+", "the retained handle reached the intended paragraph");
  } finally {
    paragraphs.length = 0;
    for (const p of savedParas2) paragraphs.push(p);
  }
  writerSession = false;
}

// Slice 58: AddText strips CR (upstream CRun.AddText skips it) so it cannot split a body paragraph and
// shift ordinals, and so GetText stays consistent with what was written.
{
  const p1 = Api.CreateParagraph();
  p1.AddText("A\rB\r\nC\nD");
  assert.strictEqual(p1.GetText(), "AB\nC\nD", "paragraph AddText drops CR, keeps LF (detached GetText)");
  const runCR = Api.CreateRun();
  runCR.AddText("x\ry\rz");
  assert.strictEqual(runCR.GetText(), "xyz", "run AddText drops CR");
  const p2 = Api.CreateParagraph();
  p2.AddText("\r\r"); // an all-CR string collapses to empty text
  assert.strictEqual(p2.GetText(), "", "an all-CR AddText yields empty text");
}

// --- Slice 59: ApiTextPr.SetHighlight named palette + ApiCore language (MLR-70). --------------
// SetHighlight stores a packed 0xRRGGBB int (or -1 for "none"), case-insensitively, and NEVER reuses
// the foreground `color` key. An unknown name keeps the previous value (upstream's switch falls through).
{
  const pr = Api.CreateTextPr();
  assert.strictEqual(pr.SetHighlight("yellow"), pr, "SetHighlight returns this for chaining");
  assert.strictEqual(pr._props.highlight, 0xFFFF00);
  assert.strictEqual(pr._props.color, undefined, "highlight must not touch the foreground color");
  assert.strictEqual(pr.SetHighlight("GREEN")._props.highlight, 0x00FF00, "case-insensitive");
  assert.strictEqual(pr.SetHighlight("darkblue")._props.highlight, 0x00008B);
  assert.strictEqual(pr.SetHighlight("lightgray")._props.highlight, 0xD3D3D3);
  // "none" clears to -1 (Writer's no-highlight sentinel).
  assert.strictEqual(pr.SetHighlight("none")._props.highlight, -1);
  // An unknown name leaves the previous value untouched (does NOT throw, does NOT clear).
  assert.strictEqual(pr.SetHighlight("chartreuse")._props.highlight, -1, "unknown name keeps prior");
  assert.strictEqual(pr.SetHighlight("none"), pr);
  // "NONE" (upper-case) is an unknown name upstream (its check is the literal "none"), so it preserves.
  pr.SetHighlight("red");
  assert.strictEqual(pr.SetHighlight("NONE")._props.highlight, 0xFF0000, "only lowercase none clears");
  // The prototype key must not be mistaken for a colour: hasOwnProperty guards "constructor".
  assert.strictEqual(pr.SetHighlight("constructor")._props.highlight, 0xFF0000, "prototype keys are unknown");
  // Upstream parity: a non-string or absent argument is a no-op that returns `this` (ADR-003 rule 9
  // forbids throwing where ONLYOFFICE returns a value). The prior value must survive untouched.
  assert.strictEqual(pr.SetHighlight(0xFFFF00), pr, "non-string is a no-op, returns this");
  assert.strictEqual(pr._props.highlight, 0xFF0000, "non-string preserves the previous value");
  assert.strictEqual(pr.SetHighlight(), pr, "absent argument is a no-op, returns this");
  assert.strictEqual(pr._props.highlight, 0xFF0000, "absent argument preserves the previous value");
  // Paragraph-wide SetHighlight reuses the same validator through the generic paragraph setter loop.
  const hp = Api.CreateParagraph();
  assert.strictEqual(hp.SetHighlight("blue"), hp, "ApiParagraph.SetHighlight returns this");
}

// SetHighlight travels through every text-property receiver with the `highlight` key, unchanged. The
// search-hit and selection paths are the two the pinned plugin uses (results[i].SetTextPr / range.SetTextPr).
{
  writerSession = true;
  const doc = Api.GetDocument();
  beginCommand();
  const hits = doc.Search("Alpha", false);
  let before = calls.length;
  hits[0].SetTextPr(Api.CreateTextPr().SetHighlight("yellow"));
  assert.strictEqual(calls[before][0], "writer.searchHitSetTextPr");
  assert.deepStrictEqual(calls[before][1][2], { highlight: 0xFFFF00 });
  before = calls.length;
  doc.GetRangeBySelect().SetTextPr(Api.CreateTextPr().SetHighlight("none"));
  // GetRangeBySelect first probes calc.activeSheetName (which throws in a Writer session), so the
  // native text write is the LAST call, not the first after `before`.
  assert.strictEqual(calls[calls.length - 1][0], "writer.setTextPr");
  assert.deepStrictEqual(calls[calls.length - 1][1], [{ highlight: -1 }]);
}

// ApiDocument.GetCore() -> ApiCore: SetLanguage writes document metadata natively and returns undefined;
// GetLanguage reads it back live (no page cache). A bad tag is refused before any native call.
{
  writerSession = true;
  const doc = Api.GetDocument();
  beginCommand();
  const core = doc.GetCore();
  assert.strictEqual(core.GetLanguage(), "en-US", "GetLanguage reads the metadata tag");
  let before = calls.length;
  assert.strictEqual(core.SetLanguage("fr-FR"), undefined, "SetLanguage returns undefined (upstream)");
  assert.strictEqual(calls[before][0], "writer.setCoreLanguage");
  assert.deepStrictEqual(calls[before][1], ["fr-FR"]);
  assert.strictEqual(core.GetLanguage(), "fr-FR", "GetLanguage reflects the write");
  const beforeReject = calls.length;
  assert.throws(() => core.SetLanguage(""), /expected one BCP-47/);
  assert.throws(() => core.SetLanguage(42), /expected one BCP-47/);
  assert.throws(() => core.SetLanguage("fr_FR"), /expected a language tag/);
  // JS regex must agree with native parseLanguageTag: language[-REGION], region exactly 2 letters.
  assert.throws(() => core.SetLanguage("zh-Hant"), /expected a language tag/);      // script subtag (4 letters)
  assert.throws(() => core.SetLanguage("es-419"), /expected a language tag/);       // numeric region
  assert.throws(() => core.SetLanguage("fr-A1"), /expected a language tag/);        // digit in region
  assert.throws(() => core.SetLanguage("sr-Latn-RS"), /expected a language tag/);   // script + region
  assert.strictEqual(calls.length, beforeReject, "a refused SetLanguage must not reach the document");
  coreLanguage = "en-US"; // reset for any later block
}

// Every method name used above must be one of the native operations
const names = new Set(calls.map(function (c) { return c[0]; }));
for (const n of names) {
  assert.ok(/^(calc|writer)\./.test(n), "unexpected native op " + n);
}

console.log("test_api_shim: PASS");
