// Calc formula read fixture. Mirrors the pinned, unmodified Serbian Text Converter cell path
// (sdkjs-plugins/content/serbian-text-converter/code.js:275-378):
//   selection.ForEach(cell -> {formula: cell.GetFormula(), value: cell.GetValue()})
//   convertibleCellText: a formula cell is NOT transliterated
//   writeCellUpdates: SetValue for every planned update
// With GetFormula missing, the plugin's own try/catch substitutes "", the formula cell is treated
// as literal text, and SetValue flattens it -- a data-loss prediction this gate must reproduce.
//
// Every helper is declared INSIDE the callCommand callback: callCommand evaluates the callback in
// a separate JS context, so plugin-scope functions are not visible there (ReferenceError).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function expect(condition, message) {
        if (!condition) throw new Error(message);
      }
      function convertibleCellText(cell) {
        if (!cell) return null;
        if (typeof cell.formula === "string" && cell.formula.charAt(0) === "=") return null;
        var value = cell.value;
        if (typeof value === "number" || typeof value === "boolean") return null;
        if (value === null || typeof value === "undefined") return null;
        var text = String(value);
        if (text.replace(/^\s+|\s+$/g, "") === "") return null;
        return text;
      }
      function toLatin(text) {
        return text.replace(/\u0416/g, "\u017d").replace(/\u0435/g, "e")
          .replace(/\u043d/g, "n").replace(/\u0430/g, "a");
      }

      var sheet = Api.GetActiveSheet();
      expect(sheet.GetName() === "Sheet1", "GetName() = " + JSON.stringify(sheet.GetName()));
      var selection = sheet.GetSelection();
      var cells = [];
      var readError = "";
      selection.ForEach(function (cell) {
        var formula = "";
        try {
          formula = cell.GetFormula();
        } catch (error) {
          // Upstream: a missing getter is silently replaced by "".
          formula = "";
          readError = String(error);
        }
        if (typeof formula !== "string") formula = "";
        cells.push({
          address: cell.GetAddress(false, false),
          formula: formula,
          value: cell.GetValue()
        });
      });
      expect(cells.length === 2, "ForEach visited " + cells.length + " cells");

      var updates = [];
      for (var i = 0; i < cells.length; i++) {
        var text = convertibleCellText(cells[i]);
        if (text === null) continue;
        var next = toLatin(text);
        if (next !== text) updates.push({ address: cells[i].address, text: next });
      }
      for (var u = 0; u < updates.length; u++) {
        expect(sheet.GetRange(updates[u].address).SetValue(updates[u].text) === true,
          "SetValue(" + updates[u].address + ") must return true");
      }

      // Report the in-command observation; the Python gate judges the real document instead.
      var out = [];
      for (var c = 0; c < cells.length; c++) {
        out.push(cells[c].address + "=" + JSON.stringify(cells[c].formula));
      }
      sheet.GetRange("A1").SetValue("PASSED " + out.join(" ") + " error=" + JSON.stringify(readError));

      // GetFormula CONTRACT assertions on typed cells the Python seeded in column T. Upstream GetFormula
      // on one cell = "="+formula for a formula (matrix included) else GetValue2 (the value WITHOUT format).
      // The host must NOT return XCell.getFormula() for non-formula cells: that apostrophe-escapes
      // numeric-looking text ("007" -> "'007") and doubles an existing apostrophe. Type is asserted too,
      // because a number (VALUE) and a string (TEXT) must stay distinguishable, as in ONLYOFFICE.
      function probe(addr) {
        try {
          var v = sheet.GetRange(addr).GetFormula();
          return typeof v + ":" + JSON.stringify(v);
        } catch (e) {
          return "ERR:" + e.message;
        }
      }
      var contract = {
        numericText: probe("T1"), // seeded text "007"  -> string:"007"  (NOT "'007")
        apostropheText: probe("T2"), // seeded text "'007" -> string:"'007" (NOT "''007")
        value: probe("T3"),        // seeded 42          -> number:42
        matrix: probe("T4"),       // seeded {=T3*2}     -> string:"=T3*2" (braces stripped)
        empty: probe("T5"),        // empty             -> string:""
        formula: probe("T6"),      // =1+2              -> string:"=1+2"
        plain: probe("T7")         // "Hello"           -> string:"Hello"
      };
      sheet.GetRange("Z1").SetValue(JSON.stringify(contract));
      return "ok";
    }, false, false);
  };
})();
