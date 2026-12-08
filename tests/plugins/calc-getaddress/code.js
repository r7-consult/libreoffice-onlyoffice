// Calc GetAddress fixture. Proves the two shim members upstream plugins call:
//   Api.GetSelection()                  -> the active sheet's live ApiRange selection
//   ApiRange.GetAddress(RowAbs, ColAbs) -> an xlA1 address string over calc.rangeBounds
//   ApiRange.Address                    -> GetAddress(true, true)
// Hooks-off build: there is no test hook to answer with, so every precondition is asserted INSIDE
// the callCommand callback and the command throws on the first mismatch. A shim or native failure
// then surfaces as a host.log "command|error" line and the marker never appears.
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

      // 1. Single cell: relative and absolute xlA1.
      expect(sheet.GetRange("B2").GetAddress() === "B2",
        "B2 relative = " + JSON.stringify(sheet.GetRange("B2").GetAddress()));
      expect(sheet.GetRange("B2").GetAddress(true, true) === "$B$2",
        "B2 absolute = " + JSON.stringify(sheet.GetRange("B2").GetAddress(true, true)));
      // 2. The Address property is GetAddress(true, true).
      expect(sheet.GetRange("B2").Address === "$B$2",
        "B2 Address = " + JSON.stringify(sheet.GetRange("B2").Address));

      // 3. A rectangular range.
      expect(sheet.GetRange("A1:B2").GetAddress() === "A1:B2",
        "A1:B2 relative = " + JSON.stringify(sheet.GetRange("A1:B2").GetAddress()));
      expect(sheet.GetRange("A1:B2").GetAddress(true, true) === "$A$1:$B$2",
        "A1:B2 absolute = " + JSON.stringify(sheet.GetRange("A1:B2").GetAddress(true, true)));

      // 4. Whole-column and whole-row: these prove the address math runs over the native
      //    rangeBounds (which is not a 256-cell-capped rect) and never parses the string in JS.
      expect(sheet.GetRange("A:A").GetAddress() === "A:A",
        "A:A = " + JSON.stringify(sheet.GetRange("A:A").GetAddress()));
      expect(sheet.GetRange("1:1").GetAddress() === "1:1",
        "1:1 = " + JSON.stringify(sheet.GetRange("1:1").GetAddress()));

      // 5. Api.GetSelection() is Api.GetActiveSheet().GetSelection(); the gate selects C3, so its
      //    address is "C3" (the build's default relative form).
      var selection = Api.GetSelection();
      expect(selection.GetClassType() === "range",
        "selection GetClassType() = " + JSON.stringify(selection.GetClassType()));
      expect(selection.GetAddress(false, false) === "C3",
        "selection GetAddress() = " + JSON.stringify(selection.GetAddress(false, false)));

      // 6. A refusal must be loud: xlR1C1 / External / RelativeTo are unproven and refused.
      var refused = false;
      try {
        sheet.GetRange("B2").GetAddress(false, false, "xlR1C1");
      } catch (error) {
        refused = /RefStyle/.test(String(error));
      }
      expect(refused, "GetAddress must refuse xlR1C1");

      // 7. The single deliberate edit the gate observes. Every read above must leave the document
      //    content untouched (the gate asserts the seeded neighbours are intact and there is one Undo).
      sheet.GetRange("A1").SetValue("PASSED");
      return "ok";
    }, false, false);
  };
})();
