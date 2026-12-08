// ApiParagraph paragraph-wide character properties fixture (slice 38, MLR-51). Hooks-off build:
// there is no LogTest reply, so every assertion runs INSIDE the single command and throws on
// mismatch; only after all of them pass does the fixture append the marker "PASSED" to BRAVO.
// The Python gate re-reads the paragraph portions through UNO, so a missing marker means an
// assertion threw (host.log carries "command|error").
//
// Seed (created by the gate): paragraph 0 = "ALPHA" (default formatting),
// paragraph 1 = "BRAVO" split into two runs — "BR" bold 20pt and "AVO" plain 12pt.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("para-chars assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      // 1. LIVE path: format every run of BRAVO through the paragraph-wide character setters.
      var bravo = doc.GetElement(1);
      assert(bravo.SetBold(true) === bravo, "SetBold returns the paragraph");
      assert(bravo.SetFontSize(20) === bravo, "SetFontSize returns the paragraph");
      assert(bravo.SetColor(Api.RGB(10, 20, 30)) === bravo, "SetColor returns the paragraph");
      assert(bravo.SetItalic(false) === bravo, "SetItalic(false) returns the paragraph");

      // 2. Read back through the paragraph mark: the whole paragraph carries the new properties.
      var mark = bravo.GetTextPr();
      assert(mark.GetBold() === true, "mark bold, got " + mark.GetBold());
      assert(mark.GetFontSize() === 20, "mark font size, got " + mark.GetFontSize());
      var color = mark.GetColor();
      assert(color !== null, "mark must carry an explicit colour");
      var rgb = color.GetRGB();
      assert(rgb.r === 10 && rgb.g === 20 && rgb.b === 30,
        "mark colour, got " + color.GetHex());

      // 3. ALPHA is a different paragraph: it must be untouched.
      var alpha = doc.GetElement(0).GetTextPr();
      assert(alpha.GetBold() === false, "ALPHA must not be bold");
      assert(alpha.GetFontSize() === 12, "ALPHA font size, got " + alpha.GetFontSize());
      assert(alpha.GetColor() === null, "ALPHA must have no explicit colour");

      // 4. DETACHED/Push path (cvbuilder shape): properties set before Push survive the append.
      var pushed = Api.CreateParagraph();
      assert(pushed.SetBold(true) === pushed, "detached SetBold returns the paragraph");
      assert(pushed.SetFontSize(20) === pushed, "detached SetFontSize returns the paragraph");
      pushed.AddText("CHARLIE");
      assert(doc.Push(pushed) === true, "Push returns true");
      assert(doc.GetElementsCount() === 3,
        "Push must append one paragraph, got " + doc.GetElementsCount());
      assert(doc.GetElement(2).GetText() === "CHARLIE",
        "pushed text is " + JSON.stringify(doc.GetElement(2).GetText()));
      var pushedMark = doc.GetElement(2).GetTextPr();
      assert(pushedMark.GetBold() === true, "pushed paragraph must be bold");
      assert(pushedMark.GetFontSize() === 20, "pushed paragraph font size, got " + pushedMark.GetFontSize());

      // 5. Bad argument: a paragraph setter still validates like ApiTextPr.
      var threw = false;
      try {
        bravo.SetBold("yes");
      } catch (error) {
        threw = error instanceof TypeError;
      }
      assert(threw, "SetBold with a non-boolean must throw TypeError");

      // 6. Bulk form: SetTextPr(ApiTextPr) applies the whole Pr paragraph-wide (same native owner).
      //    ALPHA is still default here, so a bold+italic Pr must turn the whole paragraph bold+italic.
      var alphaPara = doc.GetElement(0);
      assert(alphaPara.SetTextPr(Api.CreateTextPr().SetBold(true).SetItalic(true)) === true,
        "SetTextPr returns true");
      var alphaMark = alphaPara.GetTextPr();
      assert(alphaMark.GetBold() === true && alphaMark.GetItalic() === true,
        "SetTextPr must apply bold+italic to the paragraph mark, got "
        + alphaMark.GetBold() + "/" + alphaMark.GetItalic());
      assert(alphaPara.SetTextPr({}) === false, "SetTextPr with a plain object returns false");
      assert(alphaPara.SetTextPr() === false, "SetTextPr with no argument returns false");

      // 7. The single deliberate, observable edit.
      bravo.AddText("PASSED");
      assert(doc.GetElement(1).GetText() === "BRAVOPASSED",
        "marker did not land: " + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
