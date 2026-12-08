// ApiParagraph.SetStyle fixture (slice 39, MLR-52). Hooks-off build: there is no LogTest reply, so
// every assertion runs INSIDE the single command and throws on mismatch; only after all of them pass
// does the fixture append the marker "PASSED" to BRAVO. The Python gate re-reads ParaStyleName through
// UNO, so a missing marker means an assertion threw (host.log carries "command|error").
//
// Seed (created by the gate): paragraph 0 = "ALPHA" (default), paragraph 1 = "BRAVO" (default).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("para-style assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      // 1. LIVE path: apply the built-in "Heading 1" paragraph style to ALPHA. SetStyle returns the
      //    paragraph (upstream contract). At minimum the call must not throw; the Python gate reads the
      //    real ParaStyleName through UNO (ApiParaPr.GetStyle is out of scope this slice).
      var alpha = doc.GetElement(0);
      assert(alpha.SetStyle("Heading 1") === alpha, "live SetStyle returns the paragraph");

      // 2. DETACHED/Push path (cvbuilder shape): a custom paragraph style created through CreateStyle,
      //    set on a detached paragraph before Push, must survive the append.
      var custom = doc.CreateStyle("Slice 39 Style", "paragraph");
      assert(custom.GetType() === "paragraph", "custom style must be a paragraph family");
      var pushed = Api.CreateParagraph();
      assert(pushed.SetStyle(custom) === pushed, "detached SetStyle(ApiStyle) returns the paragraph");
      pushed.AddText("STYLED");

      // 3. The direct ApiParaPr form (cvbuilder via GetParaPr) records on the same bag and returns the Pr.
      var viaPr = Api.CreateParagraph();
      assert(viaPr.GetParaPr().SetStyle(custom) === viaPr.GetParaPr(),
        "ApiParaPr.SetStyle returns the Pr");
      viaPr.AddText("VIA_PR");

      // 4. A non-paragraph ApiStyle and a wrong type/arity must throw TypeError (house convention; MLR-52).
      var threw = false;
      var runStyle = doc.CreateStyle("Slice 39 Char", "run");
      try {
        alpha.SetStyle(runStyle);
      } catch (error) {
        threw = error instanceof TypeError;
      }
      assert(threw, "a non-paragraph ApiStyle must throw TypeError");

      // 5. Push both detached paragraphs (each carries its own style through paraProps).
      assert(doc.Push(pushed) === true, "Push returns true");
      assert(doc.Push(viaPr) === true, "Push(viaPr) returns true");
      assert(doc.GetElementsCount() === 4,
        "Push must append two paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(2).GetText() === "STYLED",
        "pushed text is " + JSON.stringify(doc.GetElement(2).GetText()));
      assert(doc.GetElement(3).GetText() === "VIA_PR",
        "pushed via-Pr text is " + JSON.stringify(doc.GetElement(3).GetText()));

      // 6. The single deliberate, observable edit.
      doc.GetElement(1).AddText("PASSED");
      assert(doc.GetElement(1).GetText() === "BRAVOPASSED",
        "marker did not land: " + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
