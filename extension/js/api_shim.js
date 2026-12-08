/*
 * Api shim for callCommand() sources.
 * Document operations use __ph_call(name, argsJson), which returns JSON text.
 * Detached paragraphs store plain text locally until insertion.
 *
 * Writer paragraph handles are generation-guarded: this file returns (as its evaluation result) a
 * private rotator that CommandEngine::run calls once at every command entry, so a handle saved by an
 * earlier callCommand fails closed instead of editing whatever paragraph now owns its old ordinal.
 * The rotator is NOT a plugin-visible global. AddText drops CR (like upstream CRun.AddText) so text
 * cannot split a paragraph and shift the ordinals the live handles address.
 *
 * Public surface (prototype):
 *   Api.GetActiveSheet() -> ApiWorksheet
 *   Api.GetSelection()   -> ApiRange for the active sheet's current selection
 *   Api.GetDocument()    -> ApiDocument
 *   Api.CreateParagraph() -> detached ApiParagraph
 *   ApiWorksheet.GetName()
 *   ApiWorksheet.GetRange(address) -> ApiRange
 *   ApiWorksheet.GetSelection() -> ApiRange
 *   ApiWorksheet.GetActiveCell() -> ApiRange for the single selected cell
 *   ApiWorksheet.ActiveCell -> captured cell exposing AddComment(text) only
 *   ApiRange.SetValue(value | 2D array)
 *   ApiRange.GetValue()
 *   ApiRange.GetFormula() -> the cell's formula text (one cell; a literal cell answers its text/value)
 *   ApiRange.GetClassType() -> "range"
 *   ApiRange.ForEach(callback)
 *   ApiRange.Clear()
 *   ApiRange.GetNumberFormat()
 *   ApiRange.SetNumberFormat(code)
 *   ApiRange.SetFontName(name)
 *   ApiRange.GetAddress(RowAbs, ColAbs, RefStyle) -> xlA1 address string
 *   ApiRange.Address -> absolute xlA1 address string
 *   ApiDocument.GetElementsCount()
 *   ApiDocument.GetElement(index) -> ApiParagraph
 *   ApiDocument.GetAllParagraphs()
 *   ApiDocument.GetCurrentParagraph()
 *   ApiDocument.InsertContent([one detached paragraph], isInline?)  (carries its para/char props; MLR-55)
 *   ApiDocument.SearchAndReplace({searchString, replaceString, matchCase: true})
 *   ApiParagraph.AddText(text)
 *   ApiParagraph.AddTabStop() -> this (inserts a real tab; upstream returns an ApiRun, MLR-53)
 *   ApiParagraph.AddLineBreak() -> this (inserts a soft line break; upstream returns an ApiRun, MLR-53)
 *   ApiParagraph.SetTabs([twips],[left|center|right|decimal]) -> this (false on shape mismatch; MLR-54)
 *   ApiParagraph.GetTabs() / ApiParaPr.GetTabs() -> [{Pos:twips, Val}]
 *   ApiParagraph.GetText()
 *   ApiParagraph.SetTextPr(ApiTextPr) -> bool (paragraph-wide, same owner as the Set* setters)
 *   ApiParagraph.RemoveElement(nPos)
 *   ApiParagraph.RemoveAllElements()
 *   ApiParagraph.Delete()
 *   ApiTextPr.SetBold/SetItalic/SetFontSize/SetFontFamily/SetColor/SetUnderline
 *   ApiTextPr.SetStrikeout/SetDoubleStrikeout/SetCaps/SetSmallCaps/SetSpacing(twips | null)
 *     (and the matching Get* getters, inherited by ApiRun)
 *   ApiTextPr.SetHighlight(name) -> this (ONLYOFFICE named palette; "none" clears; an unknown name
 *     keeps the previous value). Stored as a packed 0xRRGGBB int / -1 and written to Writer's
 *     CharHighlight (not CharBackColor/CharColor).
 *   ApiDocument.GetCore() -> ApiCore.SetLanguage(tag) / GetLanguage(), backed by the document's own
 *     XDocumentProperties.Language. One command Undo restores it through an XUndoAction (MLR-70).
 *   ApiRun.AddTabStop() / ApiRun.AddLineBreak() -> true (a trailing control character on that run)
 *   Api.HexColor(hex) / Api.RGB(r,g,b) / Api.AutoColor() -> ApiColor
 *   ApiColor.GetRGB() -> {r,g,b}, GetHex() -> "#RRGGBB", GetClassType/IsAutoColor/IsThemeColor
 *
 * Written from the public description of the Office JS API. Not a copy of sdkjs code.
 */
(function (global) {
  "use strict";

  function call(name, args) {
    var json = JSON.stringify(args || []);
    var text = global.__ph_call(name, json);
    return text === undefined ? null : JSON.parse(text);
  }

  // `commandTitle` is set only for a range captured from the active cell. The native side requires
  // this token to still match the running command, so a handle captured in one callCommand cannot be
  // used to edit from a later one. A plain GetRange has no token and is validated by the editable-cell
  // + unlocked-command guards instead.
  function ApiRange(sheetName, address, commandTitle) {
    this._sheet = sheetName;
    this._addr = address;
    this._commandTitle = commandTitle;
  }
  // One cell value for the native side: a finite number or a string; null and undefined clear the cell.
  // ONLYOFFICE turns null into #N/A and a boolean into a TRUE/FALSE cell; the native setDataArray cannot do either,
  // so a boolean is refused here instead of being written wrongly (docs/UNO_MAPPING.md, "Value semantics").
  function cellValue(v) {
    if (v === null || v === undefined) {
      return "";
    }
    if (typeof v === "number") {
      if (!isFinite(v)) {
        throw new TypeError("SetValue: number must be finite");
      }
      return v;
    }
    if (typeof v === "string") {
      return v;
    }
    throw new TypeError("SetValue: a cell value must be a number, a string or null");
  }

  ApiRange.prototype.SetValue = function (value) {
    var rows;
    var expand = false;
    if (Array.isArray(value)) {
      if (value.length > 0 && value.every(function (x) { return !Array.isArray(x); })) {
        rows = [value.map(cellValue)]; // a 1-D array is one row, as in ONLYOFFICE
      } else {
        rows = value.map(function (row) {
          if (!Array.isArray(row)) {
            throw new TypeError("SetValue: rows of a 2-D array must be arrays");
          }
          return row.map(cellValue);
        });
      }
    } else {
      rows = [[cellValue(value)]];
      expand = true; // a scalar fills the whole range
    }
    call("calc.setRange", expand ? [this._sheet, this._addr, rows, true] : [this._sheet, this._addr, rows]);
    return true; // ONLYOFFICE returns a boolean
  };
  // ONLYOFFICE GetValue returns typed values: a number for a numeric cell, a string for text, "" for an empty cell,
  // a bare value for one cell and an array of rows otherwise. The native side already returns numbers and strings.
  ApiRange.prototype.GetValue = function () {
    var rows = call("calc.getRange", [this._sheet, this._addr]);
    if (rows.length === 1 && rows[0].length === 1) {
      return rows[0][0];
    }
    return rows;
  };
  // ONLYOFFICE ApiRange.GetFormula (cell/apiBuilder.js:11593) answers one cell's formula text with the
  // leading "="; for a non-formula cell it falls back to GetValue2 (the value without format). The
  // host reads UNO XCell.getFormula(), which already carries the "=" for a formula and the original
  // text / formatted value otherwise, so this is a thin read. Upstream also answers a multi-cell
  // block with a 2-D array; that shape is not implemented here, so a multi-cell range is refused
  // loudly (a converter reads cell-by-cell through ForEach, which is one cell at a time).
  ApiRange.prototype.GetFormula = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetFormula: expected no arguments");
    }
    return call("calc.getFormula", [this._sheet, this._addr]);
  };
  ApiRange.prototype.GetClassType = function () {
    return "range"; // ONLYOFFICE ApiRange.GetClassType
  };
  // ONLYOFFICE row/column addresses are 1-based. The native range bounds are zero-based; the shim
  // translates at the boundary and never parses an address string itself ("A:A" and "1:1" are valid
  // ONLYOFFICE ranges too, so string parsing here would be wrong for whole-row/whole-column ranges).
  ApiRange.prototype.GetRow = function () {
    return call("calc.rangeBounds", [this._sheet, this._addr])[1] + 1;
  };
  ApiRange.prototype.GetCol = function () {
    return call("calc.rangeBounds", [this._sheet, this._addr])[0] + 1;
  };
  ApiRange.prototype.GetRowsCount = function () {
    var bounds = call("calc.rangeBounds", [this._sheet, this._addr]);
    return bounds[3] - bounds[1] + 1;
  };
  ApiRange.prototype.GetColumnsCount = function () {
    var bounds = call("calc.rangeBounds", [this._sheet, this._addr]);
    return bounds[2] - bounds[0] + 1;
  };
  ApiRange.prototype.ForEach = function (callback) {
    if (arguments.length !== 1 || typeof callback !== "function") {
      throw new TypeError("ForEach: expected one callback");
    }
    var sheet = this._sheet;
    var bounds = call("calc.iterationBounds", [sheet, this._addr]);
    var columns = bounds[2] - bounds[0] + 1;
    var rows = bounds[3] - bounds[1] + 1;
    if (columns * rows > 256) {
      throw new RangeError("ForEach: range exceeds 256 cells");
    }
    for (var row = bounds[1]; row <= bounds[3]; row++) {
      for (var column = bounds[0]; column <= bounds[2]; column++) {
        try {
          callback(new ApiRange(sheet, cellAddress(column, row)));
        } catch (error) {
          call("calc.abortIteration");
          throw error;
        }
      }
    }
    call("calc.endIteration");
  };
  ApiRange.prototype.Clear = function () {
    if (arguments.length !== 0) {
      throw new TypeError("Clear: expected no arguments");
    }
    return call("calc.clear", [this._sheet, this._addr]);
  };
  ApiRange.prototype.GetNumberFormat = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetNumberFormat: expected no arguments");
    }
    return call("calc.getNumberFormat", [this._sheet, this._addr]);
  };
  ApiRange.prototype.SetNumberFormat = function (code) {
    if (arguments.length !== 1 || typeof code !== "string") {
      throw new TypeError("SetNumberFormat: expected one format string");
    }
    return call("calc.setNumberFormat", [this._sheet, this._addr, code]);
  };
  // ONLYOFFICE ApiRange.SetFontName (cell/apiBuilder.js:11923) sets the font family for the range and
  // returns true; a protected sheet throws "Cannot modify protected sheet". The host maps it to the
  // cell's CharFontName through the same single-cell edit guards as SetNumberFormat (MLR-59).
  ApiRange.prototype.SetFontName = function (name) {
    if (arguments.length !== 1 || typeof name !== "string" || name === "") {
      throw new TypeError("SetFontName: expected one nonempty font name");
    }
    return call("calc.setFontName", [this._sheet, this._addr, name]);
  };
  // ONLYOFFICE ApiRange.AddComment(sText, sAuthor) (cell/apiBuilder.js:12433) adds a note to the
  // top-left cell of the range: text first, author optional second, returned as an ApiComment (or null
  // when the text is empty). LibreOffice Calc stores a cell note but exposes its author read-only, so the
  // host applies the note text and refuses a non-empty author rather than silently dropping it (MLR-61).
  // A range captured from ActiveCell carries its command token so a stale handle is rejected natively.
  ApiRange.prototype.AddComment = function (sText, sAuthor) {
    if (typeof sText !== "string" || sText.trim() === "") {
      return null; // upstream returns null instead of throwing for empty text
    }
    if (sAuthor !== undefined && sAuthor !== null && sAuthor !== "") {
      if (typeof sAuthor !== "string") {
        throw new TypeError("AddComment: author must be a string");
      }
      throw new TypeError("AddComment: an explicit comment author is not supported (LibreOffice exposes note authors read-only)");
    }
    call("calc.addComment", [this._sheet, this._addr, this._commandTitle || "", sText]);
    return null; // the host does not build an ApiComment object yet; return the documented null
  };
  // ONLYOFFICE ApiRange.GetAddress (cell/apiBuilder.js:11382) formats the range bounds as an xlA1
  // address. The bounds come from the native `calc.rangeBounds` (zero-based) so the shim never parses
  // the address string: "A:A" and "1:1" are valid ranges whose string form is not a plain rectangle.
  // Only the xlA1 branch and the no-External/no-RelativeTo callers are proven here; the xlR1C1 branch,
  // External and RelativeTo are refused loudly rather than answered wrongly.
  ApiRange.prototype.GetAddress = function (RowAbs, ColAbs, RefStyle, External, RelativeTo) {
    if (RefStyle !== undefined && RefStyle !== null && RefStyle !== "" && RefStyle !== "xlA1") {
      throw new TypeError("GetAddress: RefStyle " + JSON.stringify(RefStyle) + " is not supported (only xlA1)");
    }
    if (External) {
      throw new TypeError("GetAddress: External references are not supported");
    }
    if (RelativeTo !== undefined && RelativeTo !== null) {
      throw new TypeError("GetAddress: RelativeTo is not supported");
    }
    var bounds = call("calc.rangeBounds", [this._sheet, this._addr]);
    var r1 = bounds[1];
    var c1 = bounds[0];
    var r2 = bounds[3];
    var c2 = bounds[2];
    var isOneCell = r1 === r2 && c1 === c2;
    var isOneCol = c1 === c2 && r1 === 0 && r2 === 1048575;
    var isOneRow = r1 === r2 && c1 === 0 && c2 === 16383;
    var row1 = (RowAbs ? "$" : "") + (r1 + 1);
    var col1 = (ColAbs ? "$" : "") + columnLetters(c1);
    var row2 = isOneCell ? "" : ((RowAbs ? "$" : "") + (r2 + 1));
    var col2 = isOneCell ? "" : ((ColAbs ? ":$" : ":") + columnLetters(c2));
    return isOneCol ? col1 + col2 : isOneRow ? row1 + ":" + row2 : col1 + row1 + col2 + row2;
  };
  Object.defineProperty(ApiRange.prototype, "Address", {
    get: function () {
      return this.GetAddress(true, true);
    }
  });


  function ApiWorksheet(name) {
    this._name = name;
  }
  ApiWorksheet.prototype.GetName = function () {
    return this._name;
  };
  ApiWorksheet.prototype.GetRange = function (address) {
    return new ApiRange(this._name, String(address));
  };
  function columnLetters(column) {
    var letters = "";
    for (var n = column + 1; n > 0; n = Math.floor((n - 1) / 26)) {
      letters = String.fromCharCode(65 + (n - 1) % 26) + letters;
    }
    return letters;
  }
  function cellAddress(column, row) {
    return columnLetters(column) + (row + 1);
  }
  // ONLYOFFICE ApiWorksheet.GetRangeByNumber (cell/apiBuilder.js:9749) indexes from ZERO: the numbers are
  // stored verbatim in the range's bbox (Workbook.js:19247) and ApiRange.GetRow/GetCol add one
  // (apiBuilder.js:10991,11006), so GetRangeByNumber(r, c).GetRow() === r + 1. The base is inconsistent
  // upstream; translate here rather than "fixing" either side (MLR-58).
  ApiWorksheet.prototype.GetRangeByNumber = function (nRow, nCol) {
    if (arguments.length !== 2 || !Number.isInteger(nRow) || !Number.isInteger(nCol) || nRow < 0 || nCol < 0) {
      throw new TypeError("GetRangeByNumber: expected two non-negative integer indexes");
    }
    return new ApiRange(this._name, cellAddress(nCol, nRow));
  };
  ApiWorksheet.prototype.GetSelection = function () {
    var bounds = call("calc.selection", [this._name]);
    var start = cellAddress(bounds[0], bounds[1]);
    var end = cellAddress(bounds[2], bounds[3]);
    return new ApiRange(this._name, start === end ? start : start + ":" + end);
  };
  // ONLYOFFICE GetActiveCell returns the single cell the cursor sits on (not the whole selection),
  // so a multi-cell selection is refused natively rather than silently taking its top-left cell.
  ApiWorksheet.prototype.GetActiveCell = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetActiveCell: expected no arguments");
    }
    var active = call("calc.activeCell", [this._name]);
    return new ApiRange(this._name, cellAddress(active[0], active[1]), active[2]);
  };
  Object.defineProperty(ApiWorksheet.prototype, "ActiveCell", {
    get: function () {
      const sheet = this._name;
      const [column, row, commandTitle] = call("calc.activeCell", [sheet]);
      return new ApiRange(sheet, cellAddress(column, row), commandTitle);
    }
  });

  var detachedText = new WeakMap();
  // A detached paragraph's paragraph properties (jc/spacingBefore/spacingAfter/indLeft/indRight/
  // indFirstLine). Set through ApiParagraph's direct setters, read by ApiDocument.Push so the
  // formatting cvbuilder applies before pushing survives into the new body paragraph. Absent = no
  // formatting was set (Push sends null, leaving Writer's paragraph defaults alone).
  var detachedParaPrs = new WeakMap();
  // A detached paragraph's paragraph-wide character properties (SetBold/SetColor/...). Upstream stores
  // them on the paragraph via SetApplyToAll(ParaTextPr). Kept separately from the parts/runs so a run that
  // carries its own character properties is not confused with the paragraph-level ones; ApiDocument.Push
  // sends them as the third appendParagraph argument, which the native side applies to the new paragraph.
  var detachedCharPrs = new WeakMap();
  // The detached paragraph's ApiParaPr object, created on first use and then kept, so the getters
  // read back what was set (upstream hands out the paragraph's own Pr copy).
  function detachedParaPr(paragraph) {
    var pr = detachedParaPrs.get(paragraph);
    if (!pr) {
      pr = new ApiParaPr({});
      detachedParaPrs.set(paragraph, pr);
    }
    return pr;
  }
  // Detached paragraphs already deleted; a second Delete answers false (upstream posInParent === -1).
  var deletedDetached = new WeakSet();
  // Detached paragraphs already pushed; a second Push answers false (upstream IsUseInDocument).
  var pushedDetached = new WeakSet();

  // One body-paragraph index is only valid until the document's paragraph structure changes:
  // deleting a paragraph shifts later ordinals, and inserting text-form placeholders splits
  // paragraphs. A handle created by GetElement(i) therefore records the structural generation it
  // was resolved against. Any write through a handle from an older generation would silently hit
  // a DIFFERENT paragraph than the plugin asked for, so it is refused instead.
  // The generation is an OBJECT that the host's command runner replaces once per command through
  // the callback this IIFE returns, so a handle retained from a previous callCommand also fails
  // closed instead of addressing whatever paragraph now sits at the old ordinal. Reads are left
  // alone (a stale read cannot corrupt the document); Delete answers false like upstream's
  // posInParent === -1.
  var writerEpoch = 0;
  // Replace the structural generation so every paragraph/range handle resolved before it is refused.
  function bumpWriterEpoch() {
    writerEpoch = {};
  }
  function requireCurrentParagraph(paragraph, method) {
    if (paragraph._epoch !== writerEpoch) {
      throw new Error(method + ": the paragraph handle is stale (the document's paragraph "
        + "structure changed); re-read it with ApiDocument.GetElement()");
    }
  }

  function ApiParagraph(index) {
    this._index = index;
    this._epoch = writerEpoch;
  }
  // A detached paragraph is an ordered list of parts so AddText/AddElement keep their call order.
  // Each part is either {text: "..."} (plain text) or {run: ApiRun}. ONLYOFFICE renders the
  // paragraph by concatenating parts in order, so appending a run after text must not move it.
  function detachedParagraph() {
    var paragraph = new ApiParagraph(undefined);
    detachedText.set(paragraph, []);
    return paragraph;
  }
  function detachedParts(paragraph) {
    var parts = detachedText.get(paragraph);
    if (!Array.isArray(parts)) {
      // Legacy callers seeded a bare string; normalise it to a part list.
      var seeded = typeof parts === "string" ? parts : "";
      parts = [];
      if (seeded !== "") {
        parts.push({ text: seeded });
      }
      detachedText.set(paragraph, parts);
    }
    return parts;
  }
  // Serialise an ordered detached part list into the native segment array shared by Push and
  // InsertContent: plain text becomes {text}, an ApiRun becomes its text segment (with props) followed
  // by its trailing control segment, an ApiImage becomes an {image} segment, and a paragraph-level
  // tab/line-break part becomes {tab}/{lineBreak}.
  function partsToSegments(parts) {
    var segments = [];
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i];
      if (part.run) {
        segments = segments.concat(runToSegments(part.run));
      } else if (part.image) {
        var imageSegment = { src: part.image._src, widthEmu: part.image._widthEmu,
          heightEmu: part.image._heightEmu };
        // Present only when the plugin called SetWrappingStyle, so every other image path keeps
        // today's inline AS_CHARACTER insert unchanged.
        if (part.image._wrapping !== undefined) {
          imageSegment.wrapping = part.image._wrapping;
        }
        segments.push({ image: imageSegment });
      } else if (part.tab) {
        segments.push({ tab: true });
      } else if (part.lineBreak) {
        segments.push({ lineBreak: true });
      } else if (part.text !== "") {
        segments.push({ text: part.text });
      }
    }
    return segments;
  }
  // Upstream is AddElement(oElement, nPos) (word/apiBuilder.js:11484): nPos undefined appends before the
  // paragraph end; a numeric nPos splices BEFORE the child currently at that index (Add_ToContent), valid
  // 0..GetElementsCount(); nPos < 0 or above the count returns false. An unsupported element type or an
  // element already in the document also returns false (upstream never throws here). Only ApiRun is
  // modelled (images, tables, page breaks and content controls are refused, not silently dropped).
  // Both forms return a BOOLEAN like upstream, not `this`.
  ApiParagraph.prototype.AddElement = function (element, nPos) {
    if (arguments.length < 1 || arguments.length > 2) {
      throw new TypeError("AddElement: expected an element and an optional position");
    }
    if (!(element instanceof ApiRun) || element._added) {
      return false; // unsupported type / element already in the document, as upstream
    }
    if (detachedText.has(this)) {
      // Detached paragraph: splice the run before part nPos (nPos === length appends).
      var parts = this && detachedParts(this);
      if (nPos === undefined) {
        element._added = true;
        parts.push({ run: element });
        return true;
      }
      if (typeof nPos !== "number" || !isFinite(nPos) || Math.floor(nPos) !== nPos || nPos < 0
          || nPos > parts.length) {
        return false;
      }
      element._added = true;
      parts.splice(nPos, 0, { run: element });
      return true;
    }
    if (this._index === undefined) {
      throw new Error("AddElement: the paragraph is not attached to a document");
    }
    requireCurrentParagraph(this, "AddElement");
    // Live paragraph: insert the run's text before child nPos, or at the paragraph end when nPos is
    // omitted (null). The native side validates nPos against the paragraph's actual child count and
    // answers false for an out-of-range index, exactly like upstream.
    var inserted = call("writer.insertRunAt",
      [this._index, nPos === undefined ? null : nPos, runToSegments(element)]);
    if (inserted === false) {
      return false;
    }
    element._added = true;
    return true;
  };
  ApiParagraph.prototype.GetClassType = function () {
    return "paragraph";
  };
  // ApiParagraph.AddDrawing(oDrawing) (word/apiBuilder.js:11527): adds an inline drawing (here only
  // an ApiImage) to the paragraph and returns the ApiRun that now holds it. Upstream returns null
  // for a non-drawing, an already-used drawing, or a drawing with no ParaDrawing. A detached
  // paragraph stores it as an {image} part so a following InsertContent/Push carries it; a live
  // paragraph appends it to THAT paragraph (index-addressed, not the caret position) through the
  // same writer.insertRunAt owner used by AddElement, and returns a run handle. Scoped to images: a
  // shape/chart model is out of scope, so those are refused (null), not silently dropped.
  ApiParagraph.prototype.AddDrawing = function (drawing) {
    if (arguments.length !== 1 || !(drawing instanceof ApiImage) || drawing._added) {
      return null;
    }
    if (detachedText.has(this)) {
      drawing._added = true;
      detachedParts(this).push({ image: drawing });
      return new ApiRun();
    }
    if (this._index === undefined) {
      throw new Error("AddDrawing: the paragraph is not attached to a document");
    }
    requireCurrentParagraph(this, "AddDrawing");
    // nPos null appends at this paragraph's end; insertRuns alone would insert at the live caret and
    // hit the wrong paragraph when the user selected elsewhere.
    var inserted = call("writer.insertRunAt", [this._index, null, partsToSegments([{ image: drawing }])]);
    // Consume the drawing only once the native insert succeeded. A stale-handle throw or a native
    // refusal must leave `_added` false so the caller can retry the same image on a fresh paragraph.
    if (inserted === false) {
      return null;
    }
    drawing._added = true;
    return new ApiRun();
  };
  // ApiParagraph.GetElementsCount(): the number of run-like elements. A live paragraph answers with
  // the count of Writer text portions (MLR-28: Writer merges adjacent same-format text into one
  // portion, so this is exact for the shim's own child indexes, not ONLYOFFICE's logical Content).
  ApiParagraph.prototype.GetElementsCount = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetElementsCount: expected no arguments");
    }
    if (detachedText.has(this)) {
      return detachedParts(this).length;
    }
    return call("writer.paragraphChildCount", [this._index]);
  };
  // ApiParagraph.GetElement(i): one run-like element, or null out of range (upstream
  // word/apiBuilder.js:11337). On a live paragraph the result is a run handle that reads its own text
  // and character properties from the document.
  ApiParagraph.prototype.GetElement = function (index) {
    if (arguments.length !== 1 || typeof index !== "number" || !isFinite(index)
        || Math.floor(index) !== index) {
      throw new TypeError("GetElement: expected an integer index");
    }
    if (detachedText.has(this)) {
      var parts = detachedParts(this);
      if (index < 0 || index >= parts.length) {
        return null;
      }
      if (parts[index].run) {
        return parts[index].run;
      }
      var textRun = new ApiRun();
      textRun._text = parts[index].text;
      textRun._added = true;
      textRun._detachedPart = true;
      return textRun;
    }
    if (this._index === undefined) {
      throw new Error("GetElement: the paragraph is not attached to a document");
    }
    var count = call("writer.paragraphChildCount", [this._index]);
    if (index < 0 || index >= count) {
      return null;
    }
    return liveChildRun(this._index, index);
  };
  // ApiParagraph.GetTextPr(): the paragraph-mark character properties, read live (upstream returns a
  // copy of Paragraph.TextPr.Value; a detached paragraph has no live mark, so an empty snapshot).
  ApiParagraph.prototype.GetTextPr = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetTextPr: expected no arguments");
    }
    if (detachedText.has(this)) {
      return textPrSnapshot({});
    }
    return textPrSnapshot(call("writer.getTextPr", [{ kind: "paragraph", index: this._index }]));
  };
  function ApiParaPr(props) {
    this._props = Object.assign({}, props);
  }
  ApiParagraph.prototype.GetParaPr = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetParaPr: expected no arguments");
    }
    if (detachedText.has(this)) {
      // A detached paragraph (Api.CreateParagraph() before Push) has no live mark, so its Pr is a
      // local snapshot. The setters write into THAT object; ApiDocument.Push reads it back, so
      // formatting cvbuilder sets on a detached paragraph before pushing it survives the Push.
      return detachedParaPr(this);
    }
    return new ApiParaPr(call("writer.getParaProps", [{ kind: "paragraph", index: this._index }]));
  };
  [
    ["Jc", "jc"], ["SpacingBefore", "spacingBefore"], ["SpacingAfter", "spacingAfter"],
    ["IndLeft", "indLeft"], ["IndRight", "indRight"], ["IndFirstLine", "indFirstLine"]
  ].forEach(function (property) {
    var method = "Set" + property[0];
    var key = property[1];
    ApiParaPr.prototype[method] = function (value) {
      if (arguments.length !== 1 || (key === "jc" ?
        typeof value !== "string" || ["left", "right", "center", "both"].indexOf(value) === -1 :
        typeof value !== "number" || !Number.isFinite(value))) {
        throw new TypeError(method + ": invalid paragraph property value");
      }
      this._props[key] = value;
      return this;
    };
    ApiParaPr.prototype["Get" + property[0]] = function () {
      return this._props[key];
    };
    ApiParagraph.prototype[method] = function () {
      var props = new ApiParaPr();
      props[method].apply(props, arguments);
      if (detachedText.has(this)) {
        // Detached paragraph: record the property locally (Push will apply it). Upstream only
        // defines these on ApiParaPr; the direct-ApiParagraph form is the intentional extension
        // MLR-42 records, so keep it working before Push instead of refusing it.
        var pr = detachedParaPr(this);
        Object.assign(pr._props, props._props);
        return this;
      }
      requireCurrentParagraph(this, method);
      call("writer.setParaProps", [{
        target: { kind: "paragraph", index: this._index },
        props: props._props
      }]);
      return this;
    };
  });
  // Paragraph-flow members that do NOT fit the uniform one-argument table above: SetSpacingLine takes
  // (nLine, sLineRule), and SetOutlineLvl takes an optional number-or-null. KeepNext/KeepLines are plain
  // booleans but validated as booleans (the table only knows string/number). Each records into the SAME
  // detached ApiParaPr (so ApiDocument.Push carries it) or issues one writer.setParaProps on a live
  // paragraph, exactly like the six table setters. MLR-48 records the mapped limits.
  function applyParaFlow(method, props) {
    if (detachedText.has(this)) {
      Object.assign(detachedParaPr(this)._props, props);
      return this;
    }
    requireCurrentParagraph(this, method);
    call("writer.setParaProps", [{
      target: { kind: "paragraph", index: this._index },
      props: props
    }]);
    return this;
  }
  // SetSpacingLine(nLine, sLineRule): "auto" => nLine is 240ths of a line; "atLeast"/"exact" => twips.
  // Recorded under keys the native side converts (spacingLineValue/spacingLineRule).
  ApiParaPr.prototype.SetSpacingLine = function (nLine, sLineRule) {
    if (arguments.length !== 2 || typeof nLine !== "number" || !Number.isFinite(nLine)
        || typeof sLineRule !== "string"
        || ["auto", "atLeast", "exact"].indexOf(sLineRule) === -1) {
      throw new TypeError("SetSpacingLine: invalid line spacing value or rule");
    }
    this._props.spacingLineValue = nLine;
    this._props.spacingLineRule = sLineRule;
    return this;
  };
  ApiParaPr.prototype.GetSpacingLineValue = function () {
    return this._props.spacingLineValue;
  };
  ApiParaPr.prototype.GetSpacingLineRule = function () {
    return this._props.spacingLineRule;
  };
  // SetKeepNext / SetKeepLines: strictly one boolean (upstream stores the raw value).
  ["SetKeepNext", "SetKeepLines"].forEach(function (method) {
    var key = method === "SetKeepNext" ? "keepNext" : "keepLines";
    ApiParaPr.prototype[method] = function (value) {
      if (arguments.length !== 1 || typeof value !== "boolean") {
        throw new TypeError(method + ": expected one boolean");
      }
      this._props[key] = value;
      return this;
    };
    ApiParaPr.prototype["Get" + method.slice(3)] = function () {
      return this._props[key];
    };
  });
  // SetOutlineLvl(lvl): number 1..9 (1 = basic level), or omitted/null to clear. Upstream stores 0-based
  // and refuses any other type. Recorded 1-based (the native side maps identity to Writer OutlineLevel).
  ApiParaPr.prototype.SetOutlineLvl = function (lvl) {
    if (lvl === undefined || lvl === null) {
      this._props.outlineLvl = null;
      return this;
    }
    if (arguments.length !== 1 || typeof lvl !== "number" || !Number.isFinite(lvl)
        || Math.ceil(lvl) !== lvl || lvl < 1 || lvl > 9) {
      throw new TypeError("SetOutlineLvl: expected an integer 1..9, or null to clear");
    }
    this._props.outlineLvl = lvl;
    return this;
  };
  ApiParaPr.prototype.GetOutlineLvl = function () {
    var lvl = this._props.outlineLvl;
    return typeof lvl === "number" ? lvl : undefined;
  };
  [
    ["SetSpacingLine"], ["SetKeepNext"], ["SetKeepLines"], ["SetOutlineLvl"]
  ].forEach(function (entry) {
    var method = entry[0];
    var argCount = method === "SetSpacingLine" ? 2 : 1;
    ApiParagraph.prototype[method] = function () {
      var props = new ApiParaPr();
      var result = props[method].apply(props, arguments);
      if (result !== props) {
        return result; // SetOutlineLvl returns this on success; keep the passthrough return-value contract
      }
      return applyParaFlow.call(this, method, props._props);
    };
  });
  // ApiParaPr.SetStyle(style) (MLR-52): the paragraph-style base method (word/apiBuilder.js:18360-18400),
  // inherited by ApiParagraph as the direct form cvbuilder reaches through GetParaPr(). It records under
  // the SAME property key ("style") in the same bag as the six MLR-42 properties, so a detached paragraph
  // carries it through ApiDocument.Push with no second WeakMap and no new native op.
  // Argument contract (house setter convention, recorded in MLR-52): an ApiStyle of family "paragraph",
  // a non-empty string name, or null/undefined (=> "" clears). Any other type, or an ApiStyle that is not
  // paragraph family, throws TypeError with ZERO native calls. This is a DELIBERATE divergence from
  // upstream, which returns `this` silently for a wrong type; a nonexistent name still throws natively
  // (the write reaches Writer's ParaStyleName and fails there), matching upstream's throw.
  ApiParaPr.prototype.SetStyle = function (style) {
    // Arity guard: the setter takes at most one style argument. A missing argument is upstream's
    // "remove the style" (undefined), so SetStyle() is a valid clear, not an arity error.
    if (arguments.length > 1) {
      throw new TypeError("SetStyle: expected one style, name or null");
    }
    var name;
    if (style === null || style === undefined) {
      name = "";
    } else if (style instanceof ApiStyle) {
      if (style._type !== "paragraph") {
        throw new TypeError("SetStyle: expected a paragraph style");
      }
      name = style._name;
    } else if (typeof style === "string" && style !== "") {
      name = style;
    } else {
      throw new TypeError("SetStyle: expected a paragraph style, a non-empty name or null");
    }
    this._props.style = name;
    return this;
  };
  // ApiParagraph.SetStyle(style): the inherited form. It validates through ApiParaPr.SetStyle (single
  // owner) and then writes the bag exactly like the six table setters -- locally on a detached paragraph
  // (Push forwards it as paraProps), or one writer.setParaProps on a live paragraph.
  ApiParagraph.prototype.SetStyle = function () {
    var props = new ApiParaPr();
    props.SetStyle.apply(props, arguments);
    return applyParaFlow.call(this, "SetStyle", props._props);
  };
  // ApiParaPr.SetTabs(aPos, aVal) (word/apiBuilder.js:19203-19217): the ONLYOFFICE contract returns false
  // (no throw) unless BOTH arguments are arrays of EQUAL length; a mismatched shape never reaches the
  // document. Positions are twips, values are the four alignment names this host models. The array is
  // packed as [{pos,val}] under the same "tabStops" key the MLR-42 property bag uses, so a detached
  // paragraph carries it through ApiDocument.Push and a live one issues ONE writer.setParaProps (MLR-54).
  // A per-element type/name error is a TypeError (the upstream validator only checks array-ness/length),
  // raised BEFORE any native call so a bad tab never half-writes the paragraph.
  var TAB_ALIGNMENTS = ["left", "center", "right", "decimal"];
  ApiParaPr.prototype.SetTabs = function (aPos, aVal) {
    if (!(aPos instanceof Array) || !(aVal instanceof Array) || aPos.length !== aVal.length) {
      return false; // upstream: shape mismatch answers false, never throws
    }
    var stops = [];
    for (var i = 0; i < aPos.length; i++) {
      if (typeof aPos[i] !== "number" || !Number.isFinite(aPos[i])) {
        throw new TypeError("SetTabs: positions must be finite numbers (twips)");
      }
      if (TAB_ALIGNMENTS.indexOf(aVal[i]) === -1) {
        throw new TypeError("SetTabs: values must be left, center, right or decimal");
      }
      stops.push({ pos: aPos[i], val: aVal[i] });
    }
    this._props.tabStops = stops;
    return true; // upstream returns true on success (not `this`)
  };
  ApiParagraph.prototype.SetTabs = function () {
    var props = new ApiParaPr();
    var result = props.SetTabs.apply(props, arguments);
    if (result !== true) {
      return result; // a shape mismatch stays false with ZERO native calls
    }
    if (detachedText.has(this)) {
      Object.assign(detachedParaPr(this)._props, props._props);
      return this;
    }
    requireCurrentParagraph(this, "SetTabs");
    call("writer.setParaProps", [{
      target: { kind: "paragraph", index: this._index },
      props: props._props
    }]);
    return this;
  };
  // ApiParaPr.GetTabs() (word/apiBuilder.js:19225+): the custom tab stops in twips, [{Pos,Val}], read from
  // the same bag / live snapshot GetParaPr() uses. An unset bag answers [] (upstream GetEffectiveParaPr).
  ApiParaPr.prototype.GetTabs = function () {
    var stops = this._props.tabStops;
    if (!Array.isArray(stops)) {
      return [];
    }
    return stops.map(function (stop) {
      return { Pos: stop.pos, Val: stop.val };
    });
  };
  ApiParagraph.prototype.GetTabs = function () {
    return this.GetParaPr().GetTabs();
  };
  ApiParagraph.prototype.GetText = function () {
    var parts = detachedText.get(this);
    if (parts !== undefined) {
      if (typeof parts === "string") {
        return parts;
      }
      var text = "";
      for (var i = 0; i < parts.length; i++) {
        if (parts[i].run) {
          text += parts[i].run.GetText() + (parts[i].run._trailingControl === "tab" ? "\t"
            : parts[i].run._trailingControl === "lineBreak" ? "\n" : "");
        } else if (parts[i].tab) {
          text += "\t";
        } else if (parts[i].lineBreak) {
          text += "\n";
        } else {
          text += parts[i].text;
        }
      }
      return text;
    }
    return call("writer.paragraphText", [this._index]);
  };
  // ApiParagraph.Select() (word/apiBuilder.js:12847): move the document selection to cover this whole
  // paragraph and make it current. Not an edit -- it adds no Undo action. Only a live paragraph can be
  // selected; a detached one has no document position.
  ApiParagraph.prototype.Select = function () {
    if (arguments.length !== 0) {
      throw new TypeError("Select: expected no arguments");
    }
    if (detachedText.has(this) || this._index === undefined) {
      throw new TypeError("Select: a detached paragraph cannot be selected");
    }
    // Selecting a stale handle would move the selection onto whatever paragraph now sits at the old
    // index, and the caller's next paste/insert would then overwrite the wrong paragraph.
    requireCurrentParagraph(this, "Select");
    call("writer.selectParagraph", [this._index]);
    return true;
  };
  // ApiParagraph.GetRange(start, end) (word/apiBuilder.js:12790): a range over the text between two
  // UTF-16 code-unit offsets of this paragraph. ONLYOFFICE keeps ranges live on the model; this host
  // stores the paragraph index and the two offsets and resolves them natively on every call, so edits
  // between taking the range and using it are seen (MLR-67). Offsets are validated natively.
  ApiParagraph.prototype.GetRange = function (start, end) {
    if (arguments.length !== 2 || typeof start !== "number" || typeof end !== "number"
        || !isFinite(start) || !isFinite(end) || start !== Math.floor(start) || end !== Math.floor(end)
        || start < 0 || end < start) {
      throw new TypeError("GetRange: expected two non-negative integer offsets with start <= end");
    }
    if (detachedText.has(this) || this._index === undefined) {
      throw new TypeError("GetRange: a detached paragraph has no document range");
    }
    // Carry the paragraph's generation so the derived range fails closed if the paragraph it was taken
    // from is later deleted (a stale range resolves a shifted index and would edit the wrong paragraph).
    return new ApiParagraphRange(this._index, start, end, this._epoch);
  };
  // A live sub-range of one body paragraph (ApiParagraph.GetRange). Not the whole-selection
  // ApiTextRange: it addresses a fixed paragraph + offsets, and Select()/GetText() resolve them natively.
  function ApiParagraphRange(paragraphIndex, start, end, epoch) {
    this._paragraph = paragraphIndex;
    this._start = start;
    this._end = end;
    this._epoch = epoch;
  }
  ApiParagraphRange.prototype.GetClassType = function () {
    return "range"; // ONLYOFFICE ApiRange.GetClassType
  };
  ApiParagraphRange.prototype.GetText = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetText: expected no arguments");
    }
    return call("writer.paragraphRangeText", [this._paragraph, this._start, this._end]);
  };
  // ApiParagraphRange.Select() (upstream ApiRange.Select): move the live view selection onto this range
  // so InsertTextForm replaces exactly it. Not an edit; adds no Undo action.
  ApiParagraphRange.prototype.Select = function () {
    if (arguments.length !== 0) {
      throw new TypeError("Select: expected no arguments");
    }
    if (this._epoch !== writerEpoch) {
      throw new Error("Select: the range is stale (its paragraph was deleted); re-read it before use");
    }
    call("writer.rangeSelect", [this._paragraph, this._start, this._end]);
    return true;
  };
  // ApiParagraph.RemoveElement(nPos) (word/apiBuilder.js:11359): remove the element at nPos and return
  // true, or false when nPos is not an index in 0..GetElementsCount()-1. Upstream calls CorrectContent(),
  // which leaves one empty run, so the paragraph keeps at least one element. Live: empty the portion's
  // text (measured to leave exactly one empty portion); detached: drop the part, keeping one empty part.
  ApiParagraph.prototype.RemoveElement = function (nPos) {
    if (arguments.length !== 1) {
      throw new TypeError("RemoveElement: expected one position");
    }
    if (typeof nPos !== "number" || !isFinite(nPos) || Math.floor(nPos) !== nPos || nPos < 0) {
      return false; // upstream returns false for a non-position or negative index, no edit
    }
    if (detachedText.has(this)) {
      var parts = detachedParts(this);
      if (nPos < 0 || nPos >= parts.length) {
        return false;
      }
      parts.splice(nPos, 1);
      if (parts.length === 0) {
        parts.push({ text: "" }); // the empty run CorrectContent leaves behind
      }
      return true;
    }
    if (this._index === undefined) {
      throw new Error("RemoveElement: the paragraph is not attached to a document");
    }
    requireCurrentParagraph(this, "RemoveElement");
    return call("writer.removeChild", [this._index, nPos]);
  };
  // ApiParagraph.RemoveAllElements() (word/apiBuilder.js:11380): empty the paragraph, keeping one empty
  // run (CorrectContent), and return true. Live: empty every portion's text; detached: one empty part.
  ApiParagraph.prototype.RemoveAllElements = function () {
    if (arguments.length !== 0) {
      throw new TypeError("RemoveAllElements: expected no arguments");
    }
    if (detachedText.has(this)) {
      detachedText.set(this, [{ text: "" }]);
      return true;
    }
    if (this._index === undefined) {
      throw new Error("RemoveAllElements: the paragraph is not attached to a document");
    }
    requireCurrentParagraph(this, "RemoveAllElements");
    call("writer.clearParagraphChildren", [this._index]);
    return true;
  };
  // ApiParagraph.Delete() (word/apiBuilder.js:11397): delete this paragraph and its mark, returning
  // true, or false when the paragraph has no parent (upstream posInParent === -1). A detached
  // paragraph has no document position, so it is modelled as a local delete: the first Delete reports
  // success and every later call reports false, without ever reaching the document. A live delete that
  // Writer cannot perform (index out of range, or the only paragraph) comes back as false from the
  // native op as well, so this never throws for that normal case.
  ApiParagraph.prototype.Delete = function () {
    if (arguments.length !== 0) {
      throw new TypeError("Delete: expected no arguments");
    }
    if (detachedText.has(this)) {
      if (deletedDetached.has(this)) {
        return false; // already removed: nothing left to delete
      }
      deletedDetached.add(this);
      detachedText.set(this, []);
      return true;
    }
    if (this._index === undefined) {
      return false;
    }
    // A stale handle must not delete whatever now sits at its old index: answer false like a
    // paragraph with no parent (upstream posInParent === -1) instead of editing the wrong one.
    if (this._epoch !== writerEpoch) {
      return false;
    }
    var deleted = call("writer.deleteParagraph", [this._index]) === true;
    // A successful delete shifts every later paragraph down; invalidate all handles resolved before it.
    if (deleted) {
      bumpWriterEpoch();
    }
    return deleted;
  };
  ApiParagraph.prototype.AddText = function (text) {
    // Upstream sdkjs CRun.AddText skips a carriage return (word/Editor/Run.js): a TAB becomes a tab,
    // LF a soft break, and CR is dropped. Passing CR through to Writer's XSimpleText.insertString
    // would instead split the paragraph at that point and shift every later ordinal, so strip it
    // here to keep upstream text semantics and the paragraph index a handle was resolved against.
    if (typeof text === "string") {
      text = text.replace(/\r/g, "");
    }
    if (detachedText.has(this)) {
      if (typeof text !== "string") {
        throw new TypeError("AddText: detached paragraph text must be a string");
      }
      var parts = detachedText.get(this);
      if (typeof parts === "string") {
        detachedText.set(this, parts + text);
      } else {
        parts.push({ text: text });
      }
      return this;
    }
    // Appends at the end of this paragraph (ONLYOFFICE ApiParagraph.AddText). Coerce first: a plugin
    // toString() can run its own code, so the freshness check must be the last thing before dispatch.
    var value = String(text);
    requireCurrentParagraph(this, "AddText");
    call("writer.appendText", [value, this._index]);
    return this;
  };
  // ApiParagraph.AddTabStop()/AddLineBreak() (word/apiBuilder.js:11512/:11187): upstream appends a
  // CRunTab / CRunBreak(break_Line) as a new run and returns that ApiRun. Here the control character is
  // its own segment and the call returns the paragraph (`this`); MLR-53 records the return-value
  // divergence. Detached paragraphs record the part for Push; a live paragraph inserts it at its end.
  ApiParagraph.prototype.AddTabStop = function () {
    if (arguments.length !== 0) {
      throw new TypeError("ApiParagraph.AddTabStop: expected no arguments");
    }
    if (detachedText.has(this)) {
      detachedParts(this).push({ tab: true });
    } else {
      requireCurrentParagraph(this, "AddTabStop");
      call("writer.insertRunAt", [this._index, null, [{ tab: true }]]);
    }
    return this;
  };
  ApiParagraph.prototype.AddLineBreak = function () {
    if (arguments.length !== 0) {
      throw new TypeError("ApiParagraph.AddLineBreak: expected no arguments");
    }
    if (detachedText.has(this)) {
      detachedParts(this).push({ lineBreak: true });
    } else {
      requireCurrentParagraph(this, "AddLineBreak");
      call("writer.insertRunAt", [this._index, null, [{ lineBreak: true }]]);
    }
    return this;
  };
  // ApiParagraph paragraph-wide character properties (word/apiBuilder.js:11761+): SetBold/SetItalic/
  // SetFontSize/SetFontFamily/SetColor/SetUnderline/SetStrikeout/SetDoubleStrikeout/SetCaps/SetSmallCaps/
  // SetSpacing apply the property to EVERY run of the paragraph and to its mark (upstream
  // SetApplyToAll(ParaTextPr)). Validation stays with ApiTextPr so a paragraph setter cannot accept a
  // value a run setter refuses. A detached paragraph records the property and carries it through
  // ApiDocument.Push; a live paragraph issues one native write on the paragraph range (MLR-51).
  ["SetBold", "SetItalic", "SetFontSize", "SetFontFamily", "SetColor", "SetUnderline", "SetStrikeout",
   "SetDoubleStrikeout", "SetCaps", "SetSmallCaps", "SetSpacing", "SetHighlight"].forEach(function (method) {
    ApiParagraph.prototype[method] = function () {
      // ApiTextPr's setter is the single validator and produces the exact native property key/value.
      var probe = ApiTextPr.prototype[method].apply(new ApiTextPr({}), arguments);
      var props = probe._props;
      if (detachedText.has(this)) {
        var recorded = detachedCharPrs.get(this);
        if (!recorded) {
          recorded = {};
          detachedCharPrs.set(this, recorded);
        }
        Object.assign(recorded, props);
        return this;
      }
      if (this._index === undefined) {
        throw new Error(method + ": the paragraph is not attached to a document");
      }
      requireCurrentParagraph(this, method);
      call("writer.setParagraphTextPr", [{ kind: "paragraph", index: this._index }, props]);
      return this;
    };
  });
  // ApiParagraph.SetTextPr(oTextPr) (word/apiBuilder.js:12750): apply a whole ApiTextPr to every run of
  // the paragraph and its mark, i.e. the bulk form of the eleven setters above and the same native owner
  // (writer.setParagraphTextPr). Upstream returns false for a wrong argument (never throws) and true on
  // success, so this mirrors that rather than the setters' TypeError. Only the properties actually set on
  // the Pr are forwarded; a live snapshot Pr (from GetTextPr) resolves those live values through the
  // _snapshot getters, so an unmodified copy round-trips the current formatting.
  // The properties an ApiTextPr actually carries: its own _props, plus (for a live snapshot Pr from
  // GetTextPr) the resolved snapshot values it reads back. Snapshot values are read through the
  // matching getter so `null` (mixed/auto colour) and the ApiColor conversion stay in one place.
  var TEXT_PR_KEYS = [
    ["bold", "GetBold"], ["italic", "GetItalic"], ["fontSize", "GetFontSize"],
    ["fontFamily", "GetFontFamily"], ["color", "GetColor"], ["underline", "GetUnderline"],
    ["strikeout", "GetStrikeout"], ["doubleStrikeout", "GetDoubleStrikeout"], ["caps", "GetCaps"],
    ["smallCaps", "GetSmallCaps"], ["spacing", "GetSpacing"]
  ];
  function paragraphCharProps(pr) {
    var props = Object.assign({}, pr._props);
    if (!pr._snapshot) {
      return props;
    }
    TEXT_PR_KEYS.forEach(function (pair) {
      var key = pair[0];
      if (Object.prototype.hasOwnProperty.call(pr._snapshot, key)
          && !Object.prototype.hasOwnProperty.call(props, key)) {
        var value = pr[pair[1]]();
        if (value !== null && value !== undefined && value !== "") {
          props[key] = (value instanceof ApiColor) ? value._rgb.slice() : value;
        }
      }
    });
    return props;
  }
  ApiParagraph.prototype.SetTextPr = function (oTextPr) {
    if (arguments.length !== 1 || !(oTextPr instanceof ApiTextPr)) {
      return false;
    }
    var props = paragraphCharProps(oTextPr);
    if (Object.keys(props).length === 0) {
      return true; // upstream applies an empty ParaTextPr: a no-op, still true
    }
    if (detachedText.has(this)) {
      var recorded = detachedCharPrs.get(this) || {};
      Object.assign(recorded, props);
      detachedCharPrs.set(this, recorded);
      return true;
    }
    if (this._index === undefined) {
      throw new Error("SetTextPr: the paragraph is not attached to a document");
    }
    requireCurrentParagraph(this, "SetTextPr");
    call("writer.setParagraphTextPr", [{ kind: "paragraph", index: this._index }, props]);
    return true;
  };

  function ApiDocument() {}
  // ApiDocument.GetCore() (word/apiBuilder.js:10710) returns the document's metadata facade. ONLYOFFICE
  // exposes the whole ApiCore surface; this host implements exactly the two members the pinned plugin
  // calls (SetLanguage/GetLanguage) and refuses nothing else at the class level -- an unimplemented member
  // is simply absent, so a caller gets a loud TypeError instead of a silent no-op.
  ApiDocument.prototype.GetCore = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetCore: expected no arguments");
    }
    return new ApiCore();
  };
  ApiDocument.prototype.GetElementsCount = function () {
    return call("writer.paragraphCount", []);
  };
  ApiDocument.prototype.GetElement = function (index) {
    // A paragraph handle addresses a body paragraph by ordinal, and the native writers truncate a
    // fractional index (getEnd() on floor(i)), so a non-integer would silently edit a neighbour. The
    // upper bound is NOT enforced here: GetElement(GetElementsCount()) is a valid "create new" handle in
    // upstream and a later Push can make it addressable. Range resolution, not acquisition, is where an
    // ordinal shift must be caught.
    if (typeof index !== "number" || !isFinite(index) || index !== Math.floor(index) || index < 0) {
      throw new TypeError("GetElement: expected a non-negative integer paragraph index");
    }
    return new ApiParagraph(index);
  };
  // ApiDocumentContent.GetAllParagraphs(): every body paragraph as ApiParagraph[] (upstream
  // word/apiBuilder.js:6978 -> Document.GetAllParagraphs). Index order matches GetElement(i), so a
  // caller can mix the two. Body paragraphs only: text tables are not yielded here (MLR-30).
  ApiDocument.prototype.GetAllParagraphs = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetAllParagraphs: expected no arguments");
    }
    var count = call("writer.paragraphCount", []);
    var paragraphs = [];
    for (var i = 0; i < count; i++) {
      paragraphs.push(new ApiParagraph(i));
    }
    return paragraphs;
  };
  // ApiDocumentContent.GetCurrentParagraph(): the body paragraph that contains the cursor, or null
  // (upstream word/apiBuilder.js:7080 returns null when there is no paragraph). Writer only (MLR-30).
  ApiDocument.prototype.GetCurrentParagraph = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetCurrentParagraph: expected no arguments");
    }
    var index = call("writer.currentParagraph", []);
    return index === null ? null : new ApiParagraph(index);
  };
  // Upstream signature is InsertContent(content, isInline, pr) (word/apiBuilder.js:8088). Real plugins pass
  // the optional 2nd boolean: `doc.InsertContent([para], true)` (ai library, marinamoji). MLR-55: a
  // detached paragraph now carries its paragraph properties (SetTabs/SetJc/...) and paragraph-wide
  // character properties into the insertion. DEVIATION from upstream: upstream inserts the paragraph as a
  // NEW block; this host inserts into the current paragraph at the caret and applies those properties to
  // the paragraph that now holds the text (so pre-existing selection-replacement/run behaviour is
  // unchanged). easybib's `doc.InsertContent([oParagraph])` (easybib.js:242) therefore keeps its
  // SetTabs stops. `pr` (KeepTextOnly/OverwriteTableCells) is refused, not dropped, so a caller that needs
  // it fails loudly.
  ApiDocument.prototype.InsertContent = function (content, isInline) {
    if (arguments.length > 2) {
      throw new TypeError("InsertContent: insert options are not supported");
    }
    if (isInline !== undefined && typeof isInline !== "boolean") {
      throw new TypeError("InsertContent: isInline must be a boolean");
    }
    if (!Array.isArray(content) || content.length !== 1) {
      throw new TypeError("InsertContent: expected one detached paragraph");
    }
    var parts = detachedText.get(content[0]);
    if (parts === undefined) {
      throw new TypeError("InsertContent: expected one detached paragraph");
    }
    var paraPr = detachedParaPrs.get(content[0]);
    var paraProps = paraPr && Object.keys(paraPr._props).length ? Object.assign({}, paraPr._props) : null;
    var charPr = detachedCharPrs.get(content[0]);
    var charProps = charPr && Object.keys(charPr).length ? Object.assign({}, charPr) : null;
    // Plain text with no paragraph/character properties keeps the single-string fast path (no behaviour
    // change for the common `doc.InsertContent([Api.CreateParagraph().AddText("...")])` shape).
    if (paraProps === null && charProps === null) {
      var hasRun = false;
      if (typeof parts !== "string") {
        for (var p = 0; p < parts.length; p++) {
          if (parts[p].run || parts[p].tab || parts[p].lineBreak || parts[p].image) {
            hasRun = true;
            break;
          }
        }
      }
      if (typeof parts === "string" || !hasRun) {
        var text = typeof parts === "string" ? parts : "";
        if (typeof parts !== "string") {
          for (var q = 0; q < parts.length; q++) text += parts[q].text || "";
        }
        var plain = call("writer.insertText", [text]);
        // InsertContent replaces the live selection: a multi-paragraph selection can be joined, which
        // shifts every later ordinal. Invalidate conservatively after the write succeeded.
        bumpWriterEpoch();
        return plain;
      }
      var runResult = call("writer.insertRuns", [partsToSegments(parts)]);
      bumpWriterEpoch();
      return runResult;
    }
    // Properties present: insert the runs and carry the detached paragraph's properties so they land on
    // the paragraph that now holds the text (native applies para then char properties).
    var normalised = typeof parts === "string" ? (parts === "" ? [] : [{ text: parts }]) : parts;
    var carryResult = call("writer.insertRuns", [partsToSegments(normalised), paraProps, charProps]);
    bumpWriterEpoch();
    return carryResult;
  };
  ApiDocument.prototype.SearchAndReplace = function (properties) {
    if (arguments.length !== 1 || properties === null || typeof properties !== "object"
        || Array.isArray(properties)) {
      throw new TypeError("SearchAndReplace: expected one properties object");
    }
    var keys = Reflect.ownKeys(properties);
    if (keys.length !== 3 || !keys.includes("searchString") || !keys.includes("replaceString")
        || !keys.includes("matchCase")) {
      throw new TypeError("SearchAndReplace: expected exactly searchString, replaceString and matchCase");
    }
    var searchString = properties.searchString;
    var replaceString = properties.replaceString;
    var matchCase = properties.matchCase;
    if (typeof searchString !== "string" || searchString === "" || typeof replaceString !== "string"
        || matchCase !== true) {
      throw new TypeError("SearchAndReplace: expected a nonempty search string, a replacement string and matchCase: true");
    }
    call("writer.searchAndReplace", [{ searchString: searchString, replaceString: replaceString, matchCase: matchCase }]);
    // A literal replacement can span a paragraph mark, so earlier ordinals may have moved.
    bumpWriterEpoch();
  };
  // One hit of ApiDocument.Search(sText, isMatchCase) (word/apiBuilder.js:9151). ONLYOFFICE returns a
  // live ApiRange per hit, so the caller can format each hit in place. This host keeps no native range
  // handle: the hit is addressed by its INTEGER ID in the command's append-only hit vector (MLR-66).
  // The id is nonrecycling, so a handle saved across a later Search still names its own word, and it
  // carries the command generation it was found in, so a handle from an earlier command is REJECTED
  // natively instead of silently formatting whatever now sits at that id.
  function ApiSearchRange(id, generation) {
    this._id = id;
    this._generation = generation;
  }
  ApiSearchRange.prototype.GetClassType = function () {
    return "range"; // ONLYOFFICE ApiRange.GetClassType
  };
  ApiSearchRange.prototype.GetText = function () {
    if (arguments.length !== 0) {
      throw new TypeError("GetText: expected no arguments");
    }
    return call("writer.searchHitText", [this._id, this._generation]);
  };
  ApiSearchRange.prototype.SetTextPr = function (textPr) {
    if (arguments.length !== 1 || !(textPr instanceof ApiTextPr)) {
      throw new TypeError("SetTextPr: expected one ApiTextPr");
    }
    call("writer.searchHitSetTextPr", [this._id, this._generation, textPr._props]);
    return this;
  };
  // ApiRange.SetColor (word/apiBuilder.js:2171): colour exactly this hit through the same validator
  // and the same native text-property owner as ApiTextRange.SetColor, so neighbouring text is
  // untouched and the whole command is one Undo step.
  ApiSearchRange.prototype.SetColor = function (r, g, b, isAuto) {
    var pr = ApiTextPr.prototype.SetColor.apply(new ApiTextPr({}), arguments);
    call("writer.searchHitSetTextPr",
         [this._id, this._generation, { color: pr._props.color === undefined ? null : pr._props.color }]);
    return this;
  };
  // ApiDocument.Search(sText, isMatchCase) (word/apiBuilder.js:9151): literal, case-optional search
  // over the body, returning one ApiSearchRange per hit in document order. `isMatchCase` defaults to
  // false (upstream). A RegExp argument is refused: only the string form is mapped here. The native
  // side returns the {first,count} slice of its command-owned hit vector; ids never recycle, so a
  // handle from an earlier search in this command keeps naming its own hit.
  ApiDocument.prototype.Search = function (sText, isMatchCase) {
    if (arguments.length < 1 || arguments.length > 2 || typeof sText !== "string" || sText === "") {
      throw new TypeError("Search: expected a nonempty search string");
    }
    if (isMatchCase !== undefined && typeof isMatchCase !== "boolean") {
      throw new TypeError("Search: isMatchCase must be a boolean");
    }
    var hits = call("writer.find", [{ text: sText, matchCase: isMatchCase === true }]);
    var ranges = [];
    for (var i = 0; i < hits.count; i++) {
      ranges.push(new ApiSearchRange(hits.first + i, hits.generation));
    }
    return ranges;
  };
  // ApiDocumentContent.Push(oElement) (word/apiBuilder.js:6773): append a detached paragraph as a new
  // block at the end of the Writer body and return true; return false (upstream) for a non-paragraph
  // or an element already in the document. Only ApiParagraph is modelled -- tables, block content
  // controls and inline elements are refused with a TypeError rather than silently dropped, since
  // this host has no table/sdt object model (MLR-46). A receiver that is not the document (a live
  // paragraph, a detached paragraph, a bare element handle) throws BEFORE any native call.
  ApiDocument.prototype.Push = function (element) {
    if (arguments.length !== 1) {
      throw new TypeError("Push: expected one paragraph");
    }
    if (!detachedText.has(element)) {
      // Covers a live ApiParagraph (already in the body), a run/element handle, and any non-object.
      // Upstream would answer false for "not a paragraph"; a live ApiParagraph would answer false too
      // (IsUseInDocument), but a live paragraph here has no detached parts to read, so it is the
      // wrong receiver: refuse instead of sending a native call that could not carry its content.
      throw new TypeError("Push: expected a detached paragraph");
    }
    if (pushedDetached.has(element)) {
      return false; // already pushed: upstream IsUseInDocument() -> false, no native call
    }
    var parts = detachedParts(element);
    var segments = partsToSegments(parts);
    // Paragraph formatting set on the detached paragraph (cvbuilder does SetJc/SetSpacingAfter before
    // Push). Absent means null, so Writer's paragraph defaults are left alone.
    var pr = detachedParaPrs.get(element);
    var paraProps = pr && Object.keys(pr._props).length ? Object.assign({}, pr._props) : null;
    // Paragraph-wide character properties (cvbuilder does SetBold/SetFontSize/SetColor before Push).
    // Sent as the third argument so the native side applies them to the whole new paragraph (MLR-51).
    var charPr = detachedCharPrs.get(element);
    var charProps = charPr && Object.keys(charPr).length ? Object.assign({}, charPr) : null;
    call("writer.appendParagraph", [segments, paraProps, charProps]);
    pushedDetached.add(element);
    return true;
  };

  var Api = {
    GetActiveSheet: function () {
      return new ApiWorksheet(call("calc.activeSheetName", []));
    },
    // Upstream cell/apiBuilder.js:1227 is literally `this.GetActiveSheet().GetSelection()`, so the
    // active sheet's own GetSelection preconditions and errors pass through unchanged.
    GetSelection: function () {
      return this.GetActiveSheet().GetSelection();
    },
    GetDocument: function () {
      return new ApiDocument();
    },
    CreateParagraph: function () {
      return detachedParagraph();
    },
    CreateRun: function () {
      return new ApiRun();
    },
    // Api.CreateImage(src, widthEmu, heightEmu) (word/apiBuilder.js:5191): a detached inline image
    // sized in EMU. The source must be a data: URL here; the native side decodes it (a data: URL is
    // the proven offline path -- GraphicProvider does not decode data: URLs itself). Non-positive or
    // non-finite sizes are refused so the failure is loud rather than an invisible zero-size frame.
    CreateImage: function (src, widthEmu, heightEmu) {
      if (arguments.length !== 3 || typeof src !== "string" || src === "") {
        throw new TypeError("CreateImage: expected (src, widthEmu, heightEmu)");
      }
      if (typeof widthEmu !== "number" || typeof heightEmu !== "number"
          || !isFinite(widthEmu) || !isFinite(heightEmu) || widthEmu <= 0 || heightEmu <= 0) {
        throw new TypeError("CreateImage: width and height must be positive EMU numbers");
      }
      return new ApiImage(src, widthEmu, heightEmu);
    },
    CreateTextPr: function () {
      return new ApiTextPr({});
    },
    // Colour factories (word/apiBuilder.js:5523-5570). HexColor strips an optional leading "#" and
    // parses hex; an unparsable string becomes 0 (black), matching upstream. Out-of-range channel
    // values wrap with & 0xFF and the fractional part is truncated by the bitwise operators, exactly
    // as upstream's bit packing does -- no extra validation is invented.
    RGB: function (r, g, b) {
      return new ApiColor([(r & 0xFF) | 0, (g & 0xFF) | 0, (b & 0xFF) | 0], false);
    },
    HexColor: function (hexString) {
      if (typeof hexString !== "string") {
        throw new TypeError("HexColor: expected a hex string");
      }
      var hexNumber = parseInt(hexString.replace(/^#/, ""), 16);
      if (isNaN(hexNumber)) {
        hexNumber = 0;
      }
      return new ApiColor([(hexNumber >> 16) & 0xFF, (hexNumber >> 8) & 0xFF, hexNumber & 0xFF], false);
    },
    AutoColor: function () {
      return new ApiColor([0, 0, 0], true);
    },
    // Writer delegates paragraph replacement and its formatting limits to writer.replaceTextSmart
    // (MLR-73); the caller has already split textStrings.
    // ONLYOFFICE Calc: replace each selected cell with one string from textStrings, in row-major order.
    // tab/newLine are the separators the CALLER used to build textStrings; sdkjs consumes them while
    // assembling the per-paragraph text delta, so for Calc each element is already one cell's final
    // text and is written verbatim (in-cell "\n" stays a multiline cell).
    ReplaceTextSmart: function (textStrings, tab, newLine) {
      if (arguments.length < 1 || arguments.length > 3 || !Array.isArray(textStrings)) {
        throw new TypeError("ReplaceTextSmart: expected an array of strings");
      }
      for (var i = 0; i < textStrings.length; i++) {
        if (typeof textStrings[i] !== "string") {
          throw new TypeError("ReplaceTextSmart: expected an array of strings");
        }
      }
      // tab/newLine are accepted for signature compatibility. If given they must be strings; they are
      // not re-split here because the caller already separated the text with them.
      if (tab !== undefined && typeof tab !== "string") {
        throw new TypeError("ReplaceTextSmart: tab must be a string");
      }
      if (newLine !== undefined && typeof newLine !== "string") {
        throw new TypeError("ReplaceTextSmart: newLine must be a string");
      }

      // The editor is decided natively: a Writer session has no active sheet,
      // so calc.activeSheetName throws there. Writer replaces its live selection
      // one paragraph per string (one Undo, boundaries and formatting preserved);
      // Calc writes one string per cell.
      var sheetName;
      try {
        sheetName = call("calc.activeSheetName", []);
      } catch (notCalc) {
        var wrote = call("writer.replaceTextSmart", [textStrings]) === true;
        // The write reflows paragraph structure; invalidate the Writer epoch.
        bumpWriterEpoch();
        return wrote;
      }
      var selection = new ApiWorksheet(sheetName).GetSelection();
      var rows = selection.GetValue();
      if (!Array.isArray(rows)) {
        rows = [[rows]]; // a one-cell selection returns a scalar
      } else if (rows.length && !Array.isArray(rows[0])) {
        rows = [rows]; // a one-row selection returns a flat row
      }
      // row-major reading order over the rectangular selection (calc.selection guarantees a rectangle)
      var rowCount = rows.length;
      var colCount = rowCount ? rows[0].length : 0;
      if (textStrings.length > rowCount * colCount) {
        throw new RangeError("ReplaceTextSmart: more strings than selected cells");
      }
      var k = 0;
      var out = [];
      for (var r = 0; r < rowCount && k < textStrings.length; r++) {
        var filled = 0;
        for (var c = 0; c < colCount && k < textStrings.length; c++) {
          rows[r][c] = textStrings[k++];
          filled = c + 1;
        }
        if (filled) {
          // Emit only the cells this row received, so other cells of the selection are never
          // rewritten with their current (possibly formula-computed) values.
          out.push(rows[r].slice(0, filled));
        }
      }
      if (out.length === 0) {
        return true; // nothing supplied; leave the selection untouched
      }
      selection.SetValue(out);
      return true; // ONLYOFFICE returns a boolean
    }
  };

// Writer text runs. Detached runs accumulate (text, properties) in order; adding a run to a
// detached paragraph transfers that chain, so one native command inserts the whole block with
// its character properties. ONLYOFFICE's ApiRun extends ApiTextPr and its Set* return `this`.
// ApiColor: a pure value object, matching upstream word/apiBuilder.js. A colour carries one RGB
// triple; there is no document state behind it, so every conversion is local. `_rgb` is always
// [r, g, b] integers 0..255 (auto resolves to black, as upstream's private_resolveAutoColor).
function ApiColor(rgb, isAuto) {
  this._rgb = rgb;
  this._auto = !!isAuto;
}
ApiColor.prototype.GetClassType = function () {
  return "color";
};
// Upstream returns an object {r, g, b} (word/apiBuilder.js:25348), NOT a packed integer. Plugins
// read it as rgb.r / rgb.g / rgb.b (vn-document-format/scripts/plugin.js:41).
ApiColor.prototype.GetRGB = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetRGB: expected no arguments");
  }
  return { r: this._rgb[0], g: this._rgb[1], b: this._rgb[2] };
};
// A six-digit uppercase hex string prefixed with "#", e.g. "#0A141E" (word/apiBuilder.js:25383).
ApiColor.prototype.GetHex = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetHex: expected no arguments");
  }
  var hex = ((this._rgb[0] << 16) | (this._rgb[1] << 8) | this._rgb[2]).toString(16).toUpperCase();
  while (hex.length < 6) {
    hex = "0" + hex;
  }
  return "#" + hex;
};
ApiColor.prototype.IsAutoColor = function () {
  return this._auto;
};
// Non-theme colours are never theme colours in this host; kept so `color.IsThemeColor && …` guards
// (vn-document-format/scripts/plugin.js:39) work instead of throwing.
ApiColor.prototype.IsThemeColor = function () {
  return false;
};

function ApiTextPr(props) {
  this._props = props;
}
ApiTextPr.prototype.SetBold = function (isBold) {
  if (arguments.length !== 1 || typeof isBold !== "boolean") {
    throw new TypeError("SetBold: expected one boolean");
  }
  this._props.bold = isBold;
  return this;
};
ApiTextPr.prototype.SetItalic = function (isItalic) {
  if (arguments.length !== 1 || typeof isItalic !== "boolean") {
    throw new TypeError("SetItalic: expected one boolean");
  }
  this._props.italic = isItalic;
  return this;
};
ApiTextPr.prototype.SetFontSize = function (size) {
  if (arguments.length !== 1 || typeof size !== "number" || !isFinite(size) || size <= 0 || size > 96) {
    throw new RangeError("SetFontSize: expected a finite size in points, 0 < size <= 96");
  }
  this._props.fontSize = size;
  return this;
};
ApiTextPr.prototype.SetFontFamily = function (family) {
  if (arguments.length !== 1 || typeof family !== "string" || family === "") {
    throw new TypeError("SetFontFamily: expected a nonempty family name");
  }
  this._props.fontFamily = family;
  return this;
};
// SetColor has two upstream forms (word/apiBuilder.js:17737):
//   * 9.1+: SetColor(ApiColor | null) -- null clears the explicit colour;
//   * legacy: SetColor(r, g, b[, isAuto]) -- isAuto true ignores the components.
// Both collapse to the same [r, g, b] triple or null, which is what the native side writes.
ApiTextPr.prototype.SetColor = function (r, g, b, isAuto) {
  if (arguments.length === 1) {
    if (r === null) {
      this._props.color = null;
      return this;
    }
    if (!(r instanceof ApiColor)) {
      throw new TypeError("SetColor: expected an ApiColor or null");
    }
    this._props.color = r._rgb.slice();
    return this;
  }
  if (arguments.length !== 3 && arguments.length !== 4) {
    throw new TypeError("SetColor: expected (ApiColor | null) or (r, g, b[, isAuto])");
  }
  if (arguments.length === 4 && typeof isAuto !== "boolean") {
    throw new TypeError("SetColor: isAuto must be a boolean");
  }
  // Legacy auto form: the components are ignored and the property is cleared.
  if (isAuto === true) {
    this._props.color = null;
    return this;
  }
  var components = [r, g, b];
  for (var i = 0; i < 3; i++) {
    if (typeof components[i] !== "number" || !isFinite(components[i])
        || components[i] < 0 || components[i] > 255 || Math.floor(components[i]) !== components[i]) {
      throw new RangeError("SetColor: r, g and b must be integers 0..255");
    }
  }
  this._props.color = [r, g, b];
  return this;
};
// ONLYOFFICE named highlight palette (sdkjs word/apiBuilder.js private_getHighlightColorByName:37209).
// The exact 16 names, packed as 0xRRGGBB. `green` is 0x00FF00 (not CSS green). Case-insensitive.
var HIGHLIGHT_COLORS = {
  black: 0x000000, blue: 0x0000FF, cyan: 0x00FFFF, green: 0x00FF00,
  magenta: 0xFF00FF, red: 0xFF0000, yellow: 0xFFFF00, white: 0xFFFFFF,
  darkblue: 0x00008B, darkcyan: 0x008B8B, darkgreen: 0x006400, darkmagenta: 0x800080,
  darkred: 0x8B0000, darkyellow: 0x808000, darkgray: 0xA9A9A9, lightgray: 0xD3D3D3
};
// ApiTextPr.SetHighlight(sColor) (word/apiBuilder.js:17866). Writes Writer's CharHighlight (a separate
// property from CharColor foreground and CharBackColor shading). Upstream semantics, matched exactly:
// the LITERAL lowercase "none" clears it (-1); every other name is looked up case-insensitively; an
// unknown name, a non-string, or an absent argument leaves the previous value untouched and still
// returns `this` (upstream's `private_getHighlightColorByName` falls through and the setter returns
// `this`). ADR-003 rule 9 forbids throwing where ONLYOFFICE returns a value, so this never throws.
ApiTextPr.prototype.SetHighlight = function (sColor) {
  if (sColor === "none") {
    this._props.highlight = -1;
    return this;
  }
  if (typeof sColor !== "string") {
    return this; // non-string/undefined: no-op, like upstream
  }
  var key = sColor.toLowerCase();
  if (!Object.prototype.hasOwnProperty.call(HIGHLIGHT_COLORS, key)) {
    return this; // unknown name: leave the previous value (matches upstream)
  }
  this._props.highlight = HIGHLIGHT_COLORS[key];
  return this;
};
// Getters report the properties this detached object carries, not the document's live text (the
// detached ApiTextPr/ApiRun is the only place the host records character properties). ONLYOFFICE
// returns the last value set; an unset property reads as its default. `undefined` is the honest
// answer for "never set" and is what upstream returns for an unset height, so no default is invented.
function textPrGetter(name, key, type, fallback, allowNull) {
  ApiTextPr.prototype[name] = function () {
    if (arguments.length !== 0) {
      throw new TypeError(name + ": expected no arguments");
    }
    // A live snapshot (paragraph / selection / run read) answers with the document's value, or null
    // for a mixed-format target -- upstream reports such a property as `undefined`, and a plugin's
    // `!!GetBold()` then sees false. This is distinct from a detached object that simply never set it.
    if (this._snapshot && Object.prototype.hasOwnProperty.call(this._snapshot, key)) {
      return this._snapshot[key];
    }
    if (!Object.prototype.hasOwnProperty.call(this._props, key)) {
      return fallback;
    }
    var value = this._props[key];
    // `null` is a real value for SetSpacing (upstream clears the property with it), so it must not
    // be refused as a wrong type. Every other property only ever stores its documented type.
    if (value === null && allowNull) {
      return null;
    }
    if (typeof value !== type) {
      throw new TypeError(name + ": stored " + key + " is not a " + type);
    }
    return value;
  };
}
textPrGetter("GetBold", "bold", "boolean", false);
textPrGetter("GetItalic", "italic", "boolean", false);
textPrGetter("GetFontSize", "fontSize", "number", 0);
textPrGetter("GetFontFamily", "fontFamily", "string", "");
textPrGetter("GetUnderline", "underline", "boolean", false);
textPrGetter("GetStrikeout", "strikeout", "boolean", false);
textPrGetter("GetDoubleStrikeout", "doubleStrikeout", "boolean", false);
textPrGetter("GetCaps", "caps", "boolean", false);
textPrGetter("GetSmallCaps", "smallCaps", "boolean", false);
textPrGetter("GetSpacing", "spacing", "number", 0, true);
// GetColor(): upstream returns null when unset/auto, else an ApiColor (word/apiBuilder.js:17790).
// Both a live snapshot and a detached object store colour as an [r, g, b] triple or null, so this
// does not fit the scalar textPrGetter table.
ApiTextPr.prototype.GetColor = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetColor: expected no arguments");
  }
  var value;
  if (this._snapshot && Object.prototype.hasOwnProperty.call(this._snapshot, "color")) {
    value = this._snapshot.color;
  } else if (Object.prototype.hasOwnProperty.call(this._props, "color")) {
    value = this._props.color;
  } else {
    return null;
  }
  if (value === null) {
    return null;
  }
  if (!Array.isArray(value) || value.length !== 3) {
    throw new TypeError("GetColor: stored color is not an [r, g, b] triple");
  }
  return new ApiColor(value.slice());
};
ApiTextPr.prototype.SetUnderline = function (isUnderline) {
  if (arguments.length !== 1 || typeof isUnderline !== "boolean") {
    throw new TypeError("SetUnderline: expected one boolean");
  }
  this._props.underline = isUnderline;
  return this;
};
ApiTextPr.prototype.SetStrikeout = function (isStrikeout) {
  if (arguments.length !== 1 || typeof isStrikeout !== "boolean") {
    throw new TypeError("SetStrikeout: expected one boolean");
  }
  this._props.strikeout = isStrikeout;
  return this;
};
ApiTextPr.prototype.SetDoubleStrikeout = function (isDoubleStrikeout) {
  if (arguments.length !== 1 || typeof isDoubleStrikeout !== "boolean") {
    throw new TypeError("SetDoubleStrikeout: expected one boolean");
  }
  this._props.doubleStrikeout = isDoubleStrikeout;
  return this;
};
ApiTextPr.prototype.SetCaps = function (isCaps) {
  if (arguments.length !== 1 || typeof isCaps !== "boolean") {
    throw new TypeError("SetCaps: expected one boolean");
  }
  this._props.caps = isCaps;
  return this;
};
ApiTextPr.prototype.SetSmallCaps = function (isSmallCaps) {
  if (arguments.length !== 1 || typeof isSmallCaps !== "boolean") {
    throw new TypeError("SetSmallCaps: expected one boolean");
  }
  this._props.smallCaps = isSmallCaps;
  return this;
};
// ONLYOFFICE SetSpacing takes TWIPS; `null` clears the spacing. The native side converts to Writer's
// CharKerning (1/100 mm), so the value is stored verbatim here and converted exactly once.
ApiTextPr.prototype.SetSpacing = function (spacing) {
  if (arguments.length !== 1 || (spacing !== null
      && (typeof spacing !== "number" || !isFinite(spacing)))) {
    throw new TypeError("SetSpacing: expected one finite number of twips or null");
  }
  this._props.spacing = spacing;
  return this;
};

  // ApiImage: a detached inline image handle (Api.CreateImage). Upstream wraps a ParaDrawing whose
  // only host-relevant state is the source and the EMU width/height; the inline insertion itself
  // happens when the paragraph that holds it is inserted. `_added` mirrors ApiRun's use-in-document
  // flag so AddDrawing answers null for an image that is already in a paragraph.
  function ApiImage(src, widthEmu, heightEmu) {
    this._src = src;
    this._widthEmu = widthEmu;
    this._heightEmu = heightEmu;
    // undefined => today's inline AS_CHARACTER insert; set only by SetWrappingStyle.
    this._wrapping = undefined;
    this._added = false;
  }
  ApiImage.prototype.GetClassType = function () {
    return "image"; // ONLYOFFICE ApiImage.GetClassType
  };
  // ApiDrawing.SetWrappingStyle(sType) (word/apiBuilder.js; upstream table in sdkjs ApiDrawing):
  // "inline" keeps the drawing inline; "inFront" makes it an anchored floating object with no text
  // wrap and not behind the text. The other upstream strings (square/tight/through/topAndBottom/
  // behind) are NOT implemented: the host has no measured mapping for their wrap/behind semantics,
  // so they return false (upstream also returns false for an unknown string) rather than silently
  // approximating. Returns true/false like upstream, not `this`.
  var WRAPPING_INLINE = "inline";       // AS_CHARACTER, no anchor
  var WRAPPING_IN_FRONT = "inFront";    // anchored, WrapTextMode THROUGH (Writer maps wrapNone to THROUGH, NOT NONE), not behind the text
  ApiImage.prototype.SetWrappingStyle = function (sType) {
    if (arguments.length !== 1 || typeof sType !== "string") {
      throw new TypeError("SetWrappingStyle: expected one string");
    }
    if (sType !== WRAPPING_INLINE && sType !== WRAPPING_IN_FRONT) {
      return false; // unsupported style, no mutation and no side effects
    }
    this._wrapping = sType;
    return true;
  };
  function ApiRun() {
    ApiTextPr.call(this, {});
  // ONLYOFFICE models a run as one contiguous text block with ONE character-property set (a ParaRun
  // carries a single Pr), so property setters apply to the whole run, not just later text.
  this._text = "";
  this._added = false;
  // A live run is a handle onto one paragraph child (ApiParagraph.GetElement(i)); it reads its text
  // and character properties back from the document rather than from this._text/this._props.
  this._live = false;
}
ApiRun.prototype = Object.create(ApiTextPr.prototype);
ApiRun.prototype.constructor = ApiRun;
ApiRun.prototype.GetText = function () {
  if (this._live) {
    return call("writer.paragraphChildText", [this._paragraph, this._child]);
  }
  return this._text;
};
ApiRun.prototype.GetClassType = function () {
  return "run"; // ONLYOFFICE ApiRun.GetClassType
};
ApiRun.prototype.GetTextPr = function () {
  if (this._live) {
    return textPrSnapshot(call("writer.getTextPr",
      [{ kind: "child", index: this._paragraph, child: this._child }]));
  }
  return this; // the detached run IS its own text properties, as ApiRun extends ApiTextPr
};
  ApiRun.prototype.AddText = function (text) {
    if (arguments.length !== 1 || typeof text !== "string") {
      throw new TypeError("AddText: expected one string");
    }
    if (this._added) {
      throw new Error("AddText: the run is already in the document");
    }
    // Mirror upstream CRun.AddText (word/Editor/Run.js:2115-2130): a CR is not part of a run's text,
    // so drop it rather than letting it split the paragraph when the run is inserted.
    this._text += text.replace(/\r/g, "");
    return this;
  };
// ApiRun.AddTabStop()/AddLineBreak() (word/apiBuilder.js:13701/:13677): upstream appends a CRunTab /
// CRunBreak(break_Line) to the run's content and returns true. A run here is a single text block with
// one Pr, so the only honest encoding without a new run model is ONE trailing control character after
// the run's text: AddElement expands it into a tab/line-break segment right after the text segment. This
// covers the measured mendeley shape (CreateRun().AddText(n).AddTabStop() then AddElement). It cannot
// place a control character in the MIDDLE of a run's text (there is one control slot, at the end).
ApiRun.prototype.AddTabStop = function () {
  if (arguments.length !== 0) {
    throw new TypeError("ApiRun.AddTabStop: expected no arguments");
  }
  this._trailingControl = "tab";
  return true;
};
ApiRun.prototype.AddLineBreak = function () {
  if (arguments.length !== 0) {
    throw new TypeError("ApiRun.AddLineBreak: expected no arguments");
  }
  this._trailingControl = "lineBreak";
  return true;
};
// A run serialises to one text segment (with its character-property set) followed by its trailing
// control segment, if any. Shared by AddElement (live insertRunAt), Push and InsertContent.
function runToSegments(run) {
  var segments = [];
  // A trailing control character still needs the run's (possibly empty) text segment first, so the
  // control always lands AFTER the run's text and carries the run's character properties on that text.
  if (run._text !== "" || run._trailingControl) {
    segments.push({ text: run._text, props: run._props });
  }
  if (run._trailingControl === "tab") {
    segments.push({ tab: true });
  } else if (run._trailingControl === "lineBreak") {
    segments.push({ lineBreak: true });
  }
  return segments;
}

// A detached ApiTextPr holding a live snapshot, so a getter answers with the document's values (or
// null for a mixed-format property) instead of an invented default. `snapshot` is the object returned
// by writer.getTextPr: {bold, italic, fontSize, fontFamily, color, underline}, each possibly null.
// We keep it under a distinct field so it never looks like a settable detached property bag.
function textPrSnapshot(snapshot) {
  var pr = new ApiTextPr({});
  pr._snapshot = snapshot || {};
  return pr;
}

// Writer range handle: the document's LIVE selection, re-read natively on every call. ONLYOFFICE's
// ApiDocument.GetRangeBySelect returns this, and texthighlighter/textcleaner/zotero format it in
// place (`range.SetTextPr(Api.CreateTextPr()...)`) after guarding on `range.GetText() !== ""`.
// It is deliberately not an ApiRange: ApiRange is the Calc cell wrapper and has no text cursor.
function ApiTextRange() {}
ApiTextRange.prototype.GetClassType = function () {
  return "range"; // ONLYOFFICE ApiRange.GetClassType
};
ApiTextRange.prototype.GetText = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetText: expected no arguments");
  }
  return call("writer.selectionText", []);
};
ApiTextRange.prototype.SetTextPr = function (textPr) {
  if (arguments.length !== 1 || !(textPr instanceof ApiTextPr)) {
    throw new TypeError("SetTextPr: expected one ApiTextPr");
  }
  // In-place character formatting of the existing selection: the text is not touched, so the
  // caller's content and inline objects survive (docs/adr/ADR-003, MLR-25).
  call("writer.setTextPr", [textPr._props]);
  return this;
};
// ApiTextRange.GetTextPr(): the live character properties of the current selection as a snapshot
// (upstream returns a calculated copy; a mixed selection answers null per differing property).
ApiTextRange.prototype.GetTextPr = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetTextPr: expected no arguments");
  }
  return textPrSnapshot(call("writer.getTextPr", [null]));
};
// ApiTextRange.SetColor (word/apiBuilder.js:34301): colour the existing Writer selection in place.
// The Format>Color plugin (example_search_and_change_text_background_color) calls
// GetRangeBySelect().SetColor(r,g,b,isAuto) and SetColor(null,null,null,true) on Reset
// (scripts/code.js:44-47,74-76). Validation stays with the single owner ApiTextPr.SetColor; the
// resulting {color:[r,g,b]|null} is written through the same writer.setTextPr path SetTextPr uses,
// so there is no new native op. Returns the range for chaining (upstream ApiRange.SetColor).
ApiTextRange.prototype.SetColor = function (r, g, b, isAuto) {
  var pr = ApiTextPr.prototype.SetColor.apply(new ApiTextPr({}), arguments);
  call("writer.setTextPr", [{ color: pr._props.color === undefined ? null : pr._props.color }]);
  return this;
};

// A run handle for one live paragraph child (ApiParagraph.GetElement(i)). GetText and GetTextPr
// read the document; it is not a detached ApiRun, so it carries no settable property bag.
function liveChildRun(paragraphIndex, childIndex) {
  var run = new ApiRun();
  run._added = true;
  run._live = true;
  run._paragraph = paragraphIndex;
  run._child = childIndex;
  return run;
}

// ApiCore (word/apiBuilder.js:4273, GetCore at :10710): the document metadata facade. ONLYOFFICE's
// ApiCore has ~30 members; this host implements only the language pair the pinned Text Highlighter
// calls, and that pair is the DOCUMENT metadata (XDocumentProperties.Language), not the character or
// proofing language -- GetDocumentLang still reports the default style's CharLocale and is untouched.
// Both calls are native so no stale cache can disagree with the file. SetLanguage returns undefined
// exactly like upstream `this.Core.setLanguage(...)` (:32945).
function ApiCore() {}
ApiCore.prototype.SetLanguage = function (sLanguage) {
  if (arguments.length !== 1 || typeof sLanguage !== "string" || sLanguage === "") {
    throw new TypeError("SetLanguage: expected one BCP-47 language tag");
  }
  // language[-REGION]: the pinned plugin passes "fr-FR". Script/variant/extension subtags are refused
  // rather than truncated. This regex must agree EXACTLY with the native `parseLanguageTag` (2-3 letter
  // language, one optional 2-letter region) so a tag accepted here is never refused later mid-command.
  if (!/^[A-Za-z]{2,3}(-[A-Za-z]{2})?$/.test(sLanguage)) {
    throw new TypeError("SetLanguage: expected a language tag such as fr-FR");
  }
  call("writer.setCoreLanguage", [sLanguage]);
  return undefined;
};
ApiCore.prototype.GetLanguage = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetLanguage: expected no arguments");
  }
  return call("writer.getCoreLanguage", []);
};

ApiDocument.prototype.GetRangeBySelect = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetRangeBySelect: expected no arguments");
  }
  var sheetName;
  try {
    sheetName = call("calc.activeSheetName", []);
  } catch (notCalc) {
    // A Writer session has no active sheet; the selection is a text range.
    return new ApiTextRange();
  }
  return new ApiWorksheet(sheetName).GetSelection();
};
// The Calc ApiRange has no character-formatting contract in this host. Refuse loudly instead of
// silently dropping formatting (the cell text-property model is not implemented).
ApiRange.prototype.SetTextPr = function () {
  throw new Error("SetTextPr is not supported on Calc ranges");
};

// ApiTextForm: the value returned by ApiDocument.InsertTextForm (upstream word/apiBuilder.js:3497,
// ApiFormBase). The host creates a LibreOffice inline content control and addresses it by an integer id +
// command generation (MLR-67); the control keeps the placeholder as its own visible text and the form key
// in its Tag (the ONLYOFFICE key-sharing/sync model is not reproduced).
function ApiTextForm(id, generation) {
  this._id = id;
  this._generation = generation;
}
ApiTextForm.prototype.GetClassType = function () {
  return "textForm"; // upstream ApiFormBase.GetFormType() for a text form
};
// ApiFormBase.SetPlaceholderText(sText) (word/apiBuilder.js:28982): the placeholder string, shown as the
// form's content while empty. Refuses a non-string or empty string exactly like upstream (returns false).
ApiTextForm.prototype.SetPlaceholderText = function (sText) {
  if (arguments.length !== 1 || typeof sText !== "string" || sText === "") {
    return false;
  }
  call("writer.textFormSetPlaceholder", [this._id, this._generation, sText]);
  // The placeholder is the control's visible text: a CR in it can split the body paragraph, so a
  // held ordinal may now name a different paragraph.
  bumpWriterEpoch();
  return true;
};
// ApiFormBase.GetPlaceholderText() (word/apiBuilder.js:29002): the form's current placeholder text.
ApiTextForm.prototype.GetPlaceholderText = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetPlaceholderText: expected no arguments");
  }
  return call("writer.textFormGetPlaceholder", [this._id, this._generation]);
};
// ApiFormBase.SetFormKey(sKey) (word/apiBuilder.js:28577): store the key; a non-string returns false and
// an empty string clears the key, exactly like upstream.
ApiTextForm.prototype.SetFormKey = function (sKey) {
  if (arguments.length !== 1 || typeof sKey !== "string") {
    return false;
  }
  call("writer.textFormSetKey", [this._id, this._generation, sKey]);
  return true;
};
// ApiFormBase.GetFormKey() (word/apiBuilder.js:28557): the stored key ("" when unset).
ApiTextForm.prototype.GetFormKey = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetFormKey: expected no arguments");
  }
  return call("writer.textFormGetKey", [this._id, this._generation]);
};
// ApiDocument.InsertTextForm(properties) (converterToOform ToFormsConverter.js:411; MLR-67): replace the
// live Writer selection with a text-form content control and return its ApiTextForm handle. The caller
// passes {placeholderFromSelection:false, keepSelectedTextInForm:false}; keepSelectedTextInForm=true keeps
// the selected text inside the control, and placeholderFromSelection=true is refused (needs the pre-replace
// selection text; no pinned caller uses it).
ApiDocument.prototype.InsertTextForm = function (properties) {
  if (arguments.length !== 1 || properties === null || typeof properties !== "object"
      || Array.isArray(properties)) {
    throw new TypeError("InsertTextForm: expected one properties object");
  }
  var phFromSel = properties.placeholderFromSelection;
  var keepSel = properties.keepSelectedTextInForm;
  if (phFromSel !== undefined && typeof phFromSel !== "boolean") {
    throw new TypeError("InsertTextForm: placeholderFromSelection must be a boolean");
  }
  if (keepSel !== undefined && typeof keepSel !== "boolean") {
    throw new TypeError("InsertTextForm: keepSelectedTextInForm must be a boolean");
  }
  var ref = call("writer.insertTextForm",
                 [{ placeholderFromSelection: phFromSel === true,
                    keepSelectedTextInForm: keepSel === true }]);
  // Form insertion replaces (join) or absorbs the live selection, so earlier ordinals may have moved.
  bumpWriterEpoch();
  return new ApiTextForm(ref.id, ref.generation);
};

// ---- ApiStyle (MLR-49) ------------------------------------------------------------------------
// ONLYOFFICE styles are a document-global named catalogue split into paragraph ("paragraph") and
// character ("run") families. The shim keeps no registry: an ApiStyle is just the style name, and
// every read/write resolves that name natively. GetTextPr()/GetParaPr() therefore return live
// write-through objects -- the real styletemplates plugin mutates the returned Pr and expects the
// style to change, without calling SetTextPr/SetParaPr on the style.
function ApiStyle(name, type) {
  this._name = name;
  this._type = type;
}
ApiStyle.prototype.GetClassType = function () {
  return "style";
};
ApiStyle.prototype.GetName = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetName: expected no arguments");
  }
  return this._name;
};
ApiStyle.prototype.GetType = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetType: expected no arguments");
  }
  return this._type;
};
// The live property bag for a style: ApiTextPr validation stays the single owner, and each setter
// writes the whole bag natively so the style object (not the shim) holds the value.
function styleTextPr(name) {
  var pr = new ApiTextPr({});
  pr._snapshot = call("writer.getStyleProps", [{ name: name }]).text;
  ["SetBold", "SetItalic", "SetFontSize", "SetFontFamily", "SetColor", "SetUnderline",
    "SetStrikeout", "SetDoubleStrikeout", "SetCaps", "SetSmallCaps", "SetSpacing"].forEach(function (method) {
    pr[method] = function () {
      ApiTextPr.prototype[method].apply(pr, arguments);
      call("writer.setStyleProps", [{ name: name, text: Object.assign({}, pr._props) }]);
      pr._snapshot = call("writer.getStyleProps", [{ name: name }]).text;
      return pr;
    };
  });
  return pr;
}
// Same write-through contract for paragraph properties; ApiParaPr setters keep their validation.
function styleParaPr(name) {
  var pr = new ApiParaPr(call("writer.getStyleProps", [{ name: name }]).para);
  ["SetJc", "SetSpacingBefore", "SetSpacingAfter", "SetIndLeft", "SetIndRight", "SetIndFirstLine",
    "SetSpacingLine", "SetKeepNext", "SetKeepLines", "SetOutlineLvl"].forEach(function (method) {
    pr[method] = function () {
      ApiParaPr.prototype[method].apply(pr, arguments);
      call("writer.setStyleProps", [{ name: name, para: Object.assign({}, pr._props) }]);
      return pr;
    };
  });
  return pr;
}
ApiStyle.prototype.GetTextPr = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetTextPr: expected no arguments");
  }
  return styleTextPr(this._name);
};
ApiStyle.prototype.GetParaPr = function () {
  if (arguments.length !== 0) {
    throw new TypeError("GetParaPr: expected no arguments");
  }
  return styleParaPr(this._name);
};
ApiStyle.prototype.SetTextPr = function (textPr) {
  if (arguments.length !== 1 || !(textPr instanceof ApiTextPr)) {
    throw new TypeError("SetTextPr: expected one ApiTextPr");
  }
  call("writer.setStyleProps", [{ name: this._name, text: Object.assign({}, textPr._props) }]);
  return this;
};
ApiStyle.prototype.SetParaPr = function (paraPr) {
  if (arguments.length !== 1 || !(paraPr instanceof ApiParaPr)) {
    throw new TypeError("SetParaPr: expected one ApiParaPr");
  }
  call("writer.setStyleProps", [{ name: this._name, para: Object.assign({}, paraPr._props) }]);
  return this;
};
// SetBasedOn(oStyle): upstream returns false for a non-style or a type mismatch, and a missing
// parent would silently detach the style in Writer, so the name is resolved natively first.
ApiStyle.prototype.SetBasedOn = function (oStyle) {
  if (arguments.length !== 1 || !(oStyle instanceof ApiStyle)) {
    return false;
  }
  if (oStyle._type !== this._type) {
    return false;
  }
  call("writer.setStyleBasedOn", [{ name: this._name, basedOn: oStyle._name }]);
  return true;
};
ApiDocument.prototype.GetStyle = function (styleName) {
  if (arguments.length !== 1 || typeof styleName !== "string" || styleName === "") {
    throw new TypeError("GetStyle: expected one nonempty style name");
  }
  var style = call("writer.getStyle", [styleName]);
  return style === null ? null : new ApiStyle(style.name, style.type);
};
ApiDocument.prototype.CreateStyle = function (styleName, type) {
  if (arguments.length < 1 || arguments.length > 2 || typeof styleName !== "string" || styleName === "") {
    throw new TypeError("CreateStyle: expected a nonempty style name");
  }
  if (type === undefined) {
    type = "paragraph";
  }
  if (type !== "paragraph" && type !== "run") {
    throw new TypeError("CreateStyle: style type must be \"paragraph\" or \"run\"");
  }
  var style = call("writer.createStyle", [{ name: styleName, type: type }]);
  return new ApiStyle(style.name, style.type);
};
  Api.ApiParaPr = ApiParaPr;
  global.Api = Api;
  global.ApiRange = ApiRange;
  global.ApiWorksheet = ApiWorksheet;
  global.ApiParagraph = ApiParagraph;
  global.ApiDocument = ApiDocument;
  global.ApiRun = ApiRun;
  global.ApiTextPr = ApiTextPr;
  global.ApiParaPr = ApiParaPr;
  global.ApiStyle = ApiStyle;
  Api.ApiStyle = ApiStyle;
  global.ApiColor = ApiColor;
  Api.ApiColor = ApiColor;
  global.ApiTextRange = ApiTextRange;
  global.ApiParagraphRange = ApiParagraphRange;
  global.ApiTextForm = ApiTextForm;
  // The command runner calls this at every command entry so paragraph handles saved from a
  // previous callCommand are refused (a command boundary, Undo/Redo or another plugin's edit may
  // all have moved the paragraphs). Kept private: never placed on the plugin-visible global.
  return function advanceWriterEpoch() {
    writerEpoch = {};
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
