// GetSelectedContent fixture. Proves the executeMethod seam the Chinese Formatter's Smart
// Convert relies on as its second step (scripts/code.js: GetSelectedText -> GetSelectedContent
// -> Api fallback). The result is written into the document (an observable edit), so the gate
// needs no test hooks.
//
// One fixture serves both editors; the handshake's editorType (set before init by the host)
// picks the report shape. The reply is captured before the command runs, so the reported text
// is the selection as it was when the plugin read it.
//   Calc:  A1 = "content=<text>", B1 = "got=<bool>"   (cells outside the seeded selection)
//   Writer: the selected paragraph is replaced with "content=<text> got=<bool>"
// An unimplemented/erroring method leaves the document unchanged and the gate fails on readback.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetSelectedContent", [{ type: "text" }], function (selected) {
      var ok = typeof selected === "string";
      Asc.scope = {
        text: ok ? selected : "",
        ok: ok,
        calc: (Asc.plugin.info || {}).editorType === "cell"
      };
      Asc.plugin.callCommand(function () {
        var report = "content=" + Asc.scope.text + " got=" + Asc.scope.ok;
        if (Asc.scope.calc) {
          var sheet = Api.GetActiveSheet();
          sheet.GetRange("A1").SetValue("content=" + Asc.scope.text);
          sheet.GetRange("B1").SetValue("got=" + Asc.scope.ok);
          return "done";
        }
        // Writer: InsertContent replaces the live selection, so the gate reads the text back
        // from the document instead of from a cell.
        var paragraph = Api.CreateParagraph();
        paragraph.AddText(report);
        Api.GetDocument().InsertContent([paragraph]);
        return "done";
      });
    });
  };
})();
