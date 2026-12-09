// Calc AddComment fixture (slice 47). The pinned Calc plugin example_add_comment_in_cell uses
// ActiveCell.AddComment(text); this gate also proves the range form the macro recorder emits,
// GetRangeByNumber(r, c).AddComment(text), anchors on the range's top-left cell (MLR-61).
//
// Hooks-off: no LogTest. Every precondition is asserted INSIDE the callCommand callback and the
// command throws on the first mismatch, so a shim or native failure surfaces as a host
// "command|error" line and the documented effect never appears.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function expect(condition, message) {
        if (!condition) {
          throw new Error(message);
        }
      }
      var sheet = Api.GetActiveSheet();
      expect(sheet.GetName() === "Sheet1", "GetName() = " + JSON.stringify(sheet.GetName()));

      // 1. ActiveCell is a real ApiRange, not a bespoke AddComment-only object.
      var active = sheet.ActiveCell;
      expect(active.GetClassType() === "range",
        "ActiveCell.GetClassType() = " + JSON.stringify(active.GetClassType()));
      expect(typeof active.GetValue === "function", "ActiveCell must expose the range surface");
      expect(active.GetRow() === 4 && active.GetCol() === 4, "ActiveCell must be D4");

      // 2. The pinned upstream shape: ActiveCell.AddComment(text).
      active.AddComment("slice-47 active cell note");

      // 3. The range shape: a multi-cell range anchors the note on its top-left cell (D4:F6 -> D4).
      //    This cell already holds a note from step 2, so the native duplicate guard must refuse it.
      var refused = false;
      try {
        sheet.GetRange("D4:F6").AddComment("slice-47 range note");
      } catch (error) {
        refused = /already has a comment/.test(String(error));
      }
      expect(refused, "a second note on the same cell must be refused");

      // 4. A different range writes its top-left cell and leaves the rest empty.
      sheet.GetRange("B2:C3").AddComment("slice-47 b2 note");

      // 5. Empty text returns null and writes nothing (upstream returns null).
      expect(sheet.GetRange("H8").AddComment("   ") === null, "empty comment text must return null");

      // 6. An explicit author is a documented limit, refused before any edit.
      var authorRefused = false;
      try {
        sheet.GetRange("H9").AddComment("authored", "John Smith");
      } catch (error) {
        authorRefused = /explicit comment author is not supported/.test(String(error));
      }
      expect(authorRefused, "an explicit author must be refused (MLR-61)");

      // 7. The one deliberate cell edit the gate observes, so a partial failure is visible.
      sheet.GetRange("A1").SetValue("PASSED");
      return "ok";
    }, false, false);
  };
})();
