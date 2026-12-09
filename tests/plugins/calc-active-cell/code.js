// Calc active cell fixture. Proves the two shim members the upstream plugins call
// (datepicker, icons, pixabay, random-cat, serbian-text-converter):
//   Api.GetActiveSheet().GetActiveCell() -> an ApiRange on the cursor cell in the selection
//   ApiRange.GetClassType()             -> "range"
// Hooks-off build: there is no test hook to answer with, so every precondition is asserted
// INSIDE the callCommand callback and the command throws on the first mismatch. A shim or
// native failure then surfaces as a host.log "command|error" line and the marker never appears.
(function () {
  "use strict";

  function checkActiveCell() {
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

      // 1. GetActiveCell() is the cell the cursor sits on, and it is a range object.
      var cell = sheet.GetActiveCell();
      expect(cell.GetClassType() === "range",
        "GetClassType() = " + JSON.stringify(cell.GetClassType()));

      // 2. It reads the real cell content of the selected cell.
      var value = cell.GetValue();
      expect(value === "seed-c3-value", "GetValue() = " + JSON.stringify(value));

      // 3. GetActiveCell() takes no arguments (ONLYOFFICE ApiWorksheet.GetActiveCell).
      var refused = false;
      try {
        sheet.GetActiveCell("C3");
      } catch (error) {
        refused = /GetActiveCell/.test(String(error));
      }
      expect(refused, "GetActiveCell must refuse an argument");

      // 4. The single deliberate edit the gate observes, in a cell other than the active one.
      sheet.GetRange("A1").SetValue("PASSED");
      return "ok";
    }, false, false);
  }

  Asc.plugin.init = function () {
    Asc.plugin.attachContextMenuClickEvent("check-active-cell", checkActiveCell);
    Asc.plugin.executeMethod("AddContextMenuItem", [{items: [{id: "check-active-cell", text: "Check active cell"}]}]);
  };
})();
