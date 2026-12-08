// Writer selection formatting fixture. Reproduces the upstream pattern (texthighlighter,
// textcleaner, zotero): read the live selection with Api.GetDocument().GetRangeBySelect(), guard on
// GetText(), then apply Api.CreateTextPr() properties with range.SetTextPr(pr).
//
// The gate asserts the visible result through UNO: the selection text is unchanged (formatting is in
// place, not a replacement), only the selected characters change, and one Undo reverts it.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Hooks-off build: no LogTest reply. A shim/native failure surfaces as host.log "command|error".
    Asc.plugin.callCommand(function () {
      var range = Api.GetDocument().GetRangeBySelect();
      if (!range || range.GetText() === "") {
        return "empty";
      }
      var pr = Api.CreateTextPr().SetBold(true).SetFontSize(20);
      range.SetTextPr(pr);
      return range.GetText();
    }, false, false);
  };
})();
