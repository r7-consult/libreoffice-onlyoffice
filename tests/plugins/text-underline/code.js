// Writer underline fixture. Mirrors the corpus pattern used by texthighlighter/zotero:
//   var range = Api.GetDocument().GetRangeBySelect();
//   if (range.GetText() !== "") range.SetTextPr(Api.CreateTextPr().SetUnderline(true));
// The gate selects a word through UNO, so this formats the LIVE selection in place: the text must
// stay identical and the underline must land on exactly that span inside one Undo action.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // No LogTest reply: the gate is hooks-off and asserts CharUnderline through UNO instead.
    Asc.plugin.callCommand(function () {
      var range = Api.GetDocument().GetRangeBySelect();
      if (range.GetText() === "") {
        throw new Error("nothing selected");
      }
      range.SetTextPr(Api.CreateTextPr().SetUnderline(true));
      return true;
    }, false, false);
  };
})();
