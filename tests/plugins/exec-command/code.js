// Asc.plugin.executeCommand("command", script): easybib passes a RAW Document Builder script string
// through this channel instead of calling Api directly (easybib.js:243 -> plugin_base_api.js:402-421).
// The seed check runs first through callCommand (read-only); the observable edit is produced ONLY by
// the raw script sent to executeCommand, so the Python gate proves that channel did the work. The raw
// script also appends the PASSED marker to BRAVO so the whole operation is one Undo action.
// Hooks-off: no LogTest; any host/shim failure surfaces as "command|error" in host.log.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var doc = Api.GetDocument();
      if (doc.GetElementsCount() !== 2) throw new Error("seed must be 2 paragraphs");
      if (doc.GetElement(0).GetText() !== "ALPHA") throw new Error("paragraph 0 must be ALPHA");
      if (doc.GetElement(1).GetText() !== "BRAVO") throw new Error("paragraph 1 must be BRAVO");
      return true;
    }, false, false).then(function (seeded) {
      if (seeded !== true) throw new Error("seed check failed: " + seeded);
      // easybib's exact shape: a raw statement list built as a string, not a function.
      var sScript = [
        "var oDocument = Api.GetDocument();",
        "var oParagraph = Api.CreateParagraph();",
        "oParagraph.SetTabs([4320, 7200], [\"center\", \"right\"]);",
        "oParagraph.AddTabStop();",
        "oParagraph.AddText(\"Bibliography\");",
        "oParagraph.AddLineBreak();",
        "oParagraph.AddText(\"entry\");",
        "oDocument.InsertContent([oParagraph]);",
        "oDocument.GetElement(1).AddText(\"PASSED\");",
        "return true;"
      ].join("\n");
      Asc.plugin.executeCommand("command", sScript, function (result) {
        if (result !== true) throw new Error("executeCommand callback result is not true: " + result);
      });
    }, function (err) {
      throw err;
    });
  };
})();
