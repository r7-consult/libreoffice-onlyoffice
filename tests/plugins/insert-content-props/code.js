// ApiDocument.InsertContent([para]) carrying the detached paragraph's own properties (slice 42, MLR-55).
// Hooks-off build: there is no LogTest reply, so every assertion runs INSIDE the single command and throws
// on mismatch; only after all of them pass does the fixture append "PASSED" to BRAVO. The Python gate
// re-reads the resulting paragraph's ParaTabStops and text through UNO, so a missing marker or a wrong
// value means an assertion threw (host.log carries "command|error").
//
// This is easybib's real bibliography shape (easybib.js:205-242): SetTabs -> AddTabStop -> AddText ->
// AddLineBreak -> AddText -> InsertContent([p]). The seed (created by the gate) has a caret INSIDE
// paragraph 0 ("ALPHA") so the gate also proves the insertion does not leave a blank paragraph behind.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("insert-content-props assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      var p = Api.CreateParagraph();
      assert(p.SetTabs([4320, 7200], ["center", "right"]) === p,
        "SetTabs returns the paragraph (MLR-54 divergence from upstream's boolean)");
      assert(p.AddTabStop() === p, "AddTabStop returns the paragraph (MLR-53)");
      assert(p.AddText("Bibliography") === p, "AddText returns the paragraph");
      assert(p.AddLineBreak() === p, "AddLineBreak returns the paragraph (MLR-53)");
      assert(p.AddText("entry") === p, "AddText returns the paragraph");

      // The detached bag round-trips the stops in twips before any native call.
      var bag = p.GetParaPr().GetTabs();
      assert(bag.length === 2, "detached GetTabs must report 2 stops, got " + bag.length);
      assert(bag[0].Pos === 4320 && bag[0].Val === "center",
        "detached stop 0 is " + JSON.stringify(bag[0]));
      assert(bag[1].Pos === 7200 && bag[1].Val === "right",
        "detached stop 1 is " + JSON.stringify(bag[1]));

      // easybib's exact call: no isInline, just the detached paragraph.
      assert(doc.InsertContent([p]) === true, "InsertContent returns true");

      // The insert applied to the caret paragraph; the gate proves ParaTabStops through UNO.
      doc.GetElement(1).AddText("PASSED");
      var bravo = doc.GetElement(1).GetText();
      assert(bravo === "BRAVOPASSED", "marker did not land: " + JSON.stringify(bravo));
      return true;
    }, false, false);
  };
})();
