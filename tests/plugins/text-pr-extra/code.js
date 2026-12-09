// ApiTextPr character properties (strikeout / double strikeout / caps / small caps / spacing)
// fixture. Hooks-off build: there is no LogTest reply, so every assertion runs INSIDE the single
// command and throws on mismatch; only after all of them pass does the fixture append the marker
// "PASSED" to BRAVO. The Python gate asserts that marker (and the UNO character properties) through
// UNO, so a missing marker means an assertion threw (host.log carries "command|error").
//
// Seed (created by the gate): paragraph 0 = "ALPHA", paragraph 1 = "BRAVO", and BRAVO is selected.
// The plugin formats BRAVO in place through Api.CreateTextPr() + range.SetTextPr(...), then reads the
// live selection's character properties back and checks nothing leaked, and finally inserts PASSED
// straight after BRAVO as the one deliberate, observable edit.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("textpr assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      var range = doc.GetRangeBySelect();
      assert(range.GetText() === "BRAVO",
        "the selection must be BRAVO, got " + JSON.stringify(range.GetText()));

      // 1. Format the existing selection in place with the five new character properties.
      var pr = Api.CreateTextPr();
      assert(pr.SetStrikeout(true) === pr, "SetStrikeout returns this");
      assert(pr.SetDoubleStrikeout(true) === pr, "SetDoubleStrikeout returns this");
      assert(pr.SetCaps(true) === pr, "SetCaps returns this");
      assert(pr.SetSmallCaps(true) === pr, "SetSmallCaps returns this");
      assert(pr.SetSpacing(240) === pr, "SetSpacing returns this");
      assert(range.SetTextPr(pr) === range, "SetTextPr returns the range");

      // 2. The text was NOT replaced and the properties read back from the live selection.
      //    `strikeout`/`doubleStrikeout` share Writer's single CharStrikeout and `caps`/`smallCaps`
      //    share CharCaseMap, so applying all four leaves exactly one of each pair set (last write
      //    wins). That is the mapped limitation recorded in MLR-47; the reads must reflect it.
      var live = doc.GetRangeBySelect();
      assert(live.GetText() === "BRAVO", "SetTextPr must not replace text, got " + JSON.stringify(live.GetText()));
      var read = live.GetTextPr();
      assert(read.GetStrikeout() !== read.GetDoubleStrikeout(),
        "exactly one of strikeout/doubleStrikeout must hold (CharStrikeout is shared), got "
        + read.GetStrikeout() + "/" + read.GetDoubleStrikeout());
      assert(read.GetStrikeout() === true || read.GetDoubleStrikeout() === true,
        "a strikeout must be present after setting both");
      assert(read.GetCaps() !== read.GetSmallCaps(),
        "exactly one of caps/smallCaps must hold (CharCaseMap is shared), got "
        + read.GetCaps() + "/" + read.GetSmallCaps());
      assert(read.GetCaps() === true || read.GetSmallCaps() === true,
        "a case map must be present after setting both");
      assert(read.GetSpacing() === 240, "live spacing, got " + read.GetSpacing());

      // 3. A new detached ApiTextPr is unaffected; setters return this and read back.
      var detached = Api.CreateTextPr().SetStrikeout(true).SetSpacing(null);
      assert(detached.GetStrikeout() === true, "detached strikeout");
      assert(detached.GetSpacing() === null, "SetSpacing(null) reads back null, got " + detached.GetSpacing());
      assert(Api.CreateTextPr().GetStrikeout() === false, "unset strikeout default false");
      assert(Api.CreateTextPr().GetSpacing() === 0, "unset spacing default 0");

      // 4. ALPHA is untouched: character properties on the other paragraph stay default.
      var alpha = doc.GetElement(0).GetElement(0).GetTextPr();
      assert(alpha.GetStrikeout() === false, "ALPHA must not be struck out");
      assert(alpha.GetCaps() === false, "ALPHA must not be caps");
      assert(alpha.GetSpacing() === 0, "ALPHA spacing must be 0, got " + alpha.GetSpacing());

      // 5. The single deliberate, observable edit: append PASSED straight after BRAVO.
      doc.GetElement(1).AddText("PASSED");
      assert(doc.GetElement(1).GetText() === "BRAVOPASSED",
        "marker did not land: " + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
