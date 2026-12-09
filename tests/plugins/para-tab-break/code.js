// ApiParagraph.AddTabStop / AddLineBreak fixture (slice 40, MLR-53). Hooks-off build: there is no
// LogTest reply, so every assertion runs INSIDE the single command and throws on mismatch; only after
// all of them pass does the fixture append "PASSED" to BRAVO. The Python gate re-reads the pushed
// paragraph text through UNO, so a missing marker or a wrong string means an assertion threw
// (host.log carries "command|error").
//
// Seed (created by the gate): paragraph 0 = "ALPHA", paragraph 1 = "BRAVO".
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("para-tab-break assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      // The mendeley bibliography-entry shape (minus SetTabs, out of scope): a run with its number then
      // a tab-stop, added to the paragraph, followed by a line break and trailing text.
      var p = Api.CreateParagraph();
      assert(p.AddText("entry") === p, "detached AddText returns the paragraph");
      var r = Api.CreateRun();
      r.AddText("1");
      assert(r.AddTabStop() === true, "ApiRun.AddTabStop returns true (upstream)");
      assert(p.AddElement(r) === true, "AddElement returns true");
      assert(p.AddLineBreak() === p, "ApiParagraph.AddLineBreak returns the paragraph (this)");
      p.AddText("tail");
      assert(p.GetText() === "entry1\t\ntail",
        "detached paragraph text is " + JSON.stringify(p.GetText()));

      assert(doc.Push(p) === true, "Push returns true");
      assert(doc.GetElementsCount() === 3,
        "Push must append one paragraph, got " + doc.GetElementsCount());
      var pushed = doc.GetElement(2).GetText();
      assert(pushed === "entry1\t\ntail",
        "pushed paragraph text is " + JSON.stringify(pushed));

      // The paragraph-level AddTabStop return value: this host returns `this` (upstream returns an
      // ApiRun); assert the actual contract, not a guessed one.
      var ret = Api.CreateParagraph().AddTabStop();
      assert(ret && typeof ret.GetClassType === "function" && ret.GetClassType() === "paragraph",
        "ApiParagraph.AddTabStop returns the paragraph object here (MLR-53)");

      // The single deliberate, observable edit beyond the pushed paragraph.
      doc.GetElement(1).AddText("PASSED");
      assert(doc.GetElement(1).GetText() === "BRAVOPASSED",
        "marker did not land: " + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
