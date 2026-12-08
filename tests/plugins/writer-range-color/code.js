// Format>Color shape (example_search_and_change_text_background_color/scripts/code.js:44-47): colour
// the live Writer selection with GetRangeBySelect().SetColor(r,g,b). The gate seeds "AAA BBB",
// selects "AAA", and asserts only AAA turned red, " BBB" is untouched, and one Undo reverts it.
(function () {
  "use strict";
  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var range = Api.GetDocument().GetRangeBySelect();
      if (!range || range.GetText() === "") {
        return "empty";
      }
      range.SetColor(0xEE, 0x33, 0x22, false);
      return range.GetText();
    }, false, false);
  };
})();
