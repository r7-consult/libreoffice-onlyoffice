// ReplaceTextSmart fixture. Proves the shared host seam that ONLYOFFICE text plugins
// (Chinese Formatter "Smart Convert", Serbian Text Converter, Translator, LanguageTool, ...)
// depend on: Api.ReplaceTextSmart(lines, tab, newLine) replaces the SELECTED Calc cells
// with one string per cell, in row-major order, inside the same single Undo context as the
// rest of the command.
//
// The Python test seeds the selected cells B3:B4 with known text, selects B3:B4, then shows
// the deck. On init one command runs on that live selection:
//   B3 = "SMART-1", B4 = "SMART-2"   (row-major replacement of the two selected cells)
//   A1 = "applied=true"              (ReplaceTextSmart returned true, it did not throw)
//   C1 = the replacement now in B3
//   C2 = the replacement now in B4
//   D1 = "selected"                  (GetSelection() resolved on a real selection)
// Reporting cells A1/C1/C2/D1 are outside B3:B4 so they never collide with the replaced range.
// Everything above is one command, so one Undo restores B3:B4 (and clears the report cells).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var sheet = Api.GetActiveSheet();
      var selection = sheet.GetSelection();
      var applied = Api.ReplaceTextSmart(["SMART-1", "SMART-2"], "\t", "\r");
      sheet.GetRange("A1").SetValue("applied=" + (applied === true));
      sheet.GetRange("C1").SetValue(sheet.GetRange("B3").GetValue());
      sheet.GetRange("C2").SetValue(sheet.GetRange("B4").GetValue());
      sheet.GetRange("D1").SetValue(selection ? "selected" : "none");
      return "done";
    }).catch(function () {
      // A failed command leaves A1 empty; the live gate then times out and reports it.
    });
  };
})();
