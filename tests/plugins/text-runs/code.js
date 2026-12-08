// Writer text-run fixture. Builds a paragraph out of a formatted run and plain text exactly the way
// ONLYOFFICE plugins do (Api.CreateRun / SetBold / AddElement / AddText / InsertContent), so the
// Python gate can assert the visible result through UNO: the concatenated text, the run's
// character properties, and that TAIL text after the run stays unformatted.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // No Asc.plugin.executeMethod("LogTest") reply is used here: the gate is compiled hooks-off, so
    // LogTest is not permitted, and the Python side asserts the visible text and character properties
    // directly through UNO. A shim or native failure surfaces as host.log "command|error" instead.
    Asc.plugin.callCommand(function () {
      var run = Api.CreateRun().SetBold(true).SetItalic(true).SetFontSize(20);
      run.AddText("RAN");
      var paragraph = Api.CreateParagraph();
      paragraph.AddElement(run);
      paragraph.AddText("TAIL");
      Api.GetDocument().InsertContent([paragraph]);
      return run.GetText() + "|" + run.GetClassType();
    }, false, false);
  };
})();
