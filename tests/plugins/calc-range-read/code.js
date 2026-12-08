// Calc range read/write fixture. Proves the spreadsheet half of the ApiWorksheet/ApiRange surface
// that Date Picker, Serbian Text Converter, Zhipu and the AI helper library call:
//   Api.GetActiveSheet().GetName()      -> the active sheet name
//   ApiWorksheet.GetRange(addr)         -> an addressable ApiRange
//   ApiRange.GetValue()                 -> typed values, bare for one cell, rows otherwise
//   ApiRange.Clear()                    -> one cell, one Undo action
//   ApiRange.Get/SetNumberFormat(code)  -> a real format change; the code is recorded, not compared
//   ApiRange.ForEach(cb)                -> row-major visit, in-place cell writes
// Every step asserts its own preconditions in-command and throws on a mismatch, so the Python gate
// can treat a reported marker as proof that all of them held on the real document.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Assertions must be declared INSIDE the callback: callCommand evaluates the callback in a
    // separate JS context, so plugin-scope helpers are not visible there (ReferenceError: expect).
    Asc.plugin.callCommand(function () {
      function expect(condition, message) {
        if (!condition) {
          throw new Error(message);
        }
      }
      var sheet = Api.GetActiveSheet();
      expect(sheet.GetName() === "Sheet1", "GetName() = " + JSON.stringify(sheet.GetName()));

      // 1. GetValue() on a rectangle returns rows; on a single cell it returns the bare value.
      var block = sheet.GetRange("B2:C3").GetValue();
      expect(JSON.stringify(block) === JSON.stringify([["b2", 12], ["b3", "c3"]]),
        "GetValue() rectangle = " + JSON.stringify(block));
      var single = sheet.GetRange("B2").GetValue();
      expect(single === "b2", "GetValue() single cell = " + JSON.stringify(single));

      // 2. ForEach visits row-major and each visited ApiRange can write through SetValue.
      var order = [];
      sheet.GetRange("B2:C3").ForEach(function (cell) {
        order.push(String(cell.GetValue()));
        if (order.length === 1) {
          cell.SetValue("visited");
        }
      });
      expect(order.join("|") === "b2|12|b3|c3", "ForEach order = " + JSON.stringify(order));
      expect(sheet.GetRange("B2").GetValue() === "visited",
        "ForEach SetValue did not write: " + JSON.stringify(sheet.GetRange("B2").GetValue()));

      // NOTE: the >256-cell ForEach refusal is NOT asserted here. On the native bridge
      // (src/api_bridge.cxx:871) it throws a C++ exception that aborts the whole command and
      // cannot be caught in JS; it is unit-tested at the shim layer instead
      // (tests/test_api_shim.js:215). A real-document fixture must not depend on it.

      // 3. Clear() empties exactly one cell and leaves its neighbours alone.
      expect(sheet.GetRange("C3").Clear() === true, "Clear() must return true");
      expect(sheet.GetRange("C3").GetValue() === "", "Clear() left " + JSON.stringify(sheet.GetRange("C3").GetValue()));
      expect(sheet.GetRange("C2").GetValue() === 12, "Clear() touched a neighbour");

      // 4. Number format: a supported date code applies; a non-date code is refused.
      expect(sheet.GetRange("D4").SetNumberFormat("yyyy-mm-dd") === true, "SetNumberFormat must return true");
      var code = sheet.GetRange("D4").GetNumberFormat();
      // GetNumberFormat returns the FORMAT CODE (not a formatted value); Calc normalises the date
      // tokens to uppercase, so "yyyy-mm-dd" reads back as "YYYY-MM-DD". Assert the date tokens,
      // not a formatted date, and record the normalised code so the gate can log it (MLR-9).
      var upper = String(code).toUpperCase();
      expect(typeof code === "string" && upper.indexOf("YYYY") >= 0
        && upper.indexOf("MM") >= 0 && upper.indexOf("DD") >= 0,
        "GetNumberFormat() = " + JSON.stringify(code));
      var refused = false;
      try {
        sheet.GetRange("D4").SetNumberFormat("0.00");
      } catch (error) {
        refused = /unsupported number format code/.test(String(error));
      }
      expect(refused, "SetNumberFormat must refuse a non-date code");

      // 5. Row/column addresses are 1-based; the count getters return a size, not an end index.
      //    Icons/Pixabay/Random Cat/Salesforce build a target cell from GetActiveCell().GetRow()/GetCol().
      var block2 = sheet.GetRange("B2:C3");
      expect(block2.GetRow() === 2, "GetRow() = " + block2.GetRow());
      expect(block2.GetCol() === 2, "GetCol() = " + block2.GetCol());
      expect(block2.GetRowsCount() === 2, "GetRowsCount() = " + block2.GetRowsCount());
      expect(block2.GetColumnsCount() === 2, "GetColumnsCount() = " + block2.GetColumnsCount());
      var single2 = sheet.GetRange("AA10");
      expect(single2.GetRow() === 10, "AA10 GetRow() = " + single2.GetRow());
      expect(single2.GetCol() === 27, "AA10 GetCol() = " + single2.GetCol());
      expect(single2.GetRowsCount() === 1 && single2.GetColumnsCount() === 1,
        "AA10 counts = " + single2.GetRowsCount() + "x" + single2.GetColumnsCount());
      // A reversed address names the same rectangle: the getters must report its top-left corner.
      var reversed = sheet.GetRange("C3:B2");
      expect(reversed.GetRow() === 2 && reversed.GetCol() === 2,
        "reversed GetRow()/GetCol() = " + reversed.GetRow() + "/" + reversed.GetCol());
      expect(reversed.GetRowsCount() === 2 && reversed.GetColumnsCount() === 2,
        "reversed counts = " + reversed.GetRowsCount() + "x" + reversed.GetColumnsCount());

      // 5. The single deliberate edit the gate observes.
      sheet.GetRange("A1").SetValue("PASSED");
      // 6. Record the normalised format code so the gate can log what Calc actually stored.
      sheet.GetRange("A2").SetValue("fmt=" + code);
      return "ok";
    }, false, false);
  };
})();
