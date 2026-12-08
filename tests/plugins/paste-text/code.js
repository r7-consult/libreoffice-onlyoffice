// PasteText fixture. Proves executeMethod("PasteText", [text]) on a Calc session writes a
// literal text block (newline -> row, tab -> column) starting at the selection's top-left,
// as one Undo action, without turning a leading '=' into a formula.
//
// executeMethod is page-level (extension/content/runtime.js), so it is called from init, not
// from inside callCommand. The 2x3 payload is produced by the fixture itself.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Rows split on '\n', columns on '\t'. The leading '=' must stay literal text.
    var payload = "=SUM(1,2)\tcol2\tcol3\nrow2a\trow2b\trow2c";
    Asc.plugin.executeMethod("PasteText", [payload], function (result) {
      // Report into cells the paste block does not cover so the callback is observable.
      Asc.scope = { result: result === true };
      Asc.plugin.callCommand(function () {
        var sheet = Api.GetActiveSheet();
        sheet.GetRange("A10").SetValue("result=" + Asc.scope.result);
        return "done";
      });
    });
  };
})();
