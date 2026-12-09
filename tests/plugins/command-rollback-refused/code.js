// A command runs inside one grouped Undo context so a failing script can be rolled back. When that
// context cannot be opened (the document's undo manager is locked by a running command), the command
// must be REFUSED before its script runs: otherwise a failing edit would stay in the document with
// nothing to undo while the page reports an error (the audit's lost-rollback defect).
//
// This fixture deliberately appends "-EDIT" and then throws. With the guard in place the script never
// runs, so the document keeps its seed text and the page receives a rejection. If it DID run, the text
// would gain "-EDIT" and the gate would see the edit.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var first = Api.GetDocument().GetElement(0);
      var seed = first.GetText();
      if (seed === "COLLISION") {
        Api.ReplaceTextSmart(["replacement"]); // fail before the first edit
        return "unexpected success";
      }
      first.AddText("-EDIT");
      if (seed === "CATCH") {
        try {
          Api.ReplaceTextSmart(["replacement"]); // Writer's view selection is collapsed
        } catch (error) {
          return "caught"; // the command owner still has to roll back the preceding AddText
        }
        return "unexpected success";
      }
      throw new Error("ordinary writer command failed");
    }, false, false);
  };
})();
