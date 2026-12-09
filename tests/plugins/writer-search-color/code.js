// Format>Color all shape (example_search_and_change_text_background_color/scripts/code.js:57-70):
// Search for a token, then colour EVERY returned range. The gate seeds "Alpha beta Alpha gamma alpha"
// in the body AND "Alpha in header" in the page header, searches "Alpha" case-insensitively and asserts
// the three BODY hits turn red while the header hit does NOT (body-only scope), the body text is unchanged,
// and one Undo reverts it. The checks below also prove the search contract before any colour is written:
// case-insensitivity, literal (non-regex) matching, a no-match empty result, document order, and that a
// range saved from an earlier search still names its own word (nonrecycling ids) after a later search.
// callCommand serialises this function, so every constant must live INSIDE the callback.
(function () {
  "use strict";
  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var doc = Api.GetDocument();
      var ranges = doc.Search("Alpha", false);
      if (ranges.length !== 3 ||
          doc.Search("Alpha", true).length !== 2 ||
          doc.Search("A.pha", false).length !== 0 ||
          doc.Search("zzz", false).length !== 0 ||
          ranges[0].GetText() !== "Alpha" ||
          ranges[1].GetText() !== "Alpha" ||
          ranges[2].GetText() !== "alpha") {
        throw new Error("search contract changed (count, case, literal, order or saved identity)");
      }
      // A later search must not redirect a range saved before it.
      var first = ranges[0];
      doc.Search("beta", true);
      if (first.GetText() !== "Alpha") {
        throw new Error("saved range was redirected to a later search");
      }
      for (var i = 0; i < ranges.length; i++) {
        ranges[i].SetColor(0xEE, 0x33, 0x22, false);
      }
      return ranges.length;
    }, false, false);
  };
})();
