// UndoRedo fixture. Proves executeMethod("Undo"/"Redo"/"CanUndo"/"CanRedo") act on the
// document's own undo stack, matching ONLYOFFICE's documented contract (a boolean reply;
// Undo/Redo return whether the action actually happened).
//
// Text Cleaner (textcleaner/scripts/textcleaner.js:498) and Text Highlighter
// (texthighlighter/scripts/code.js:228) revert a batch with one Undo per applied step, and
// Text Cleaner gates its UI on CanRedo (:517). The host had no branch for these names, so every
// call threw "method not supported" and the callback got `undefined`: the loops ran to
// completion and reverted nothing.
//
// Sequence started with C2 seeded and selected by the test:
//   1. callCommand SetValue("before")  -> one undo action          C2 = "before"
//   2. CanUndo                          -> true
//   3. Undo                             -> true                     C2 = seed
//   4. CanRedo                          -> true  (the undo is redoable — no new edit since)
//   5. Redo                             -> true                     C2 = "before"
//   6. CanRedo                          -> false (redo stack drained)
//   7. callCommand reports every reply AND C2's final value
// A new edit between Undo and Redo would legitimately clear the redo stack, so the sequence
// above deliberately does not make one; step 4/5 must therefore see a live redo.
//
// Commands run in an isolated QuickJS realm that sees only Asc.scope, so replies are carried
// into the report command through Asc.scope rather than page closures.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      Api.GetActiveSheet().GetRange("C2").SetValue("before");
      return "written";
    }, false, false).then(function () {
      Asc.plugin.executeMethod("CanUndo", [], function (canUndo) {
        Asc.plugin.executeMethod("Undo", [], function (undoResult) {
          Asc.plugin.executeMethod("CanRedo", [], function (canRedoBefore) {
            Asc.plugin.executeMethod("Redo", [], function (redoResult) {
              Asc.plugin.executeMethod("CanRedo", [], function (canRedoAfter) {
                Asc.scope = {
                  canUndo: canUndo === true,
                  undo: undoResult === true,
                  canRedoBefore: canRedoBefore === true,
                  redo: redoResult === true,
                  canRedoAfter: canRedoAfter === true
                };
                Asc.plugin.callCommand(function () {
                  var sheet = Api.GetActiveSheet();
                  var r = Asc.scope;
                  sheet.GetRange("A10").SetValue("canUndo=" + r.canUndo);
                  sheet.GetRange("A11").SetValue("undo=" + r.undo);
                  sheet.GetRange("A12").SetValue("canRedoBefore=" + r.canRedoBefore);
                  sheet.GetRange("A13").SetValue("redo=" + r.redo);
                  sheet.GetRange("A14").SetValue("canRedoAfter=" + r.canRedoAfter);
                  // C2 after Undo+Redo: the undone write must have been re-applied.
                  sheet.GetRange("A15").SetValue("C2=" + sheet.GetRange("C2").GetValue());
                  return "reported";
                }, false, false);
              });
            });
          });
        });
      });
    });
  };
})();
