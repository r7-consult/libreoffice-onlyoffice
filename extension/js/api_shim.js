/*
 * Api shim (stage 5). Defines the global `Api` used by callCommand() sources.
 * Ten public methods map onto the native operations in src/api_bridge.cxx through
 * __ph_call(name, argsJson), which returns a JSON text.
 *
 * Public surface (prototype):
 *   Api.GetActiveSheet() -> ApiWorksheet
 *   Api.GetDocument()    -> ApiDocument
 *   ApiWorksheet.GetName()
 *   ApiWorksheet.GetRange(address) -> ApiRange
 *   ApiRange.SetValue(value | 2D array)
 *   ApiRange.GetValue()
 *   ApiDocument.GetElementsCount()
 *   ApiDocument.GetElement(index) -> ApiParagraph
 *   ApiParagraph.AddText(text)
 *   ApiParagraph.GetText()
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

  function ApiRange(sheetName, address) {
    this._sheet = sheetName;
    this._addr = address;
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

  function ApiWorksheet(name) {
    this._name = name;
  }
  ApiWorksheet.prototype.GetName = function () {
    return this._name;
  };
  ApiWorksheet.prototype.GetRange = function (address) {
    return new ApiRange(this._name, String(address));
  };

  function ApiParagraph(index) {
    this._index = index;
  }
  ApiParagraph.prototype.GetText = function () {
    return call("writer.paragraphText", [this._index]);
  };
  ApiParagraph.prototype.AddText = function (text) {
    // Appends at the end of this paragraph (ONLYOFFICE ApiParagraph.AddText).
    call("writer.appendText", [String(text), this._index]);
    return this;
  };

  function ApiDocument() {}
  ApiDocument.prototype.GetElementsCount = function () {
    return call("writer.paragraphCount", []);
  };
  ApiDocument.prototype.GetElement = function (index) {
    return new ApiParagraph(index);
  };

  var Api = {
    GetActiveSheet: function () {
      return new ApiWorksheet(call("calc.activeSheetName", []));
    },
    GetDocument: function () {
      return new ApiDocument();
    }
  };

  global.Api = Api;
  global.ApiRange = ApiRange;
  global.ApiWorksheet = ApiWorksheet;
  global.ApiParagraph = ApiParagraph;
  global.ApiDocument = ApiDocument;
})(typeof globalThis !== "undefined" ? globalThis : this);
