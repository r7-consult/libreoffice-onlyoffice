// Multi-segment InsertContent over a live (non-collapsed) Writer selection. This is the case where
// insertString(replace=false) did NOT delete the selection and a reused cursor interleaved the
// segments (measured "ALAA\tBBCCPH\nA"). The primary gate selects [2,4) = "PH" in ALPHA and asserts
// the text and per-run formatting order through UNO. Hooks-off: a failure surfaces as command|error.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var bold = Api.CreateRun().SetBold(true);
      bold.AddText("AA");
      var plain = Api.CreateRun();
      plain.AddText("BB");
      var paragraph = Api.CreateParagraph();
      paragraph.AddElement(bold);
      paragraph.AddTabStop();
      paragraph.AddElement(plain);
      paragraph.AddLineBreak();
      paragraph.AddText("CC");
      Api.GetDocument().InsertContent([paragraph]);
      return true;
    }, false, false);
  };
})();
