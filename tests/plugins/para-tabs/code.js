// ApiParagraph.SetTabs / ApiParaPr.SetTabs fixture (slice 41, MLR-54). Hooks-off build: there is no
// LogTest reply, so every assertion runs INSIDE the single command and throws on mismatch; only after all
// of them pass does the fixture append "PASSED" to BRAVO. The Python gate re-reads the pushed paragraph's
// ParaTabStops and text through UNO, so a missing marker or a wrong value means an assertion threw
// (host.log carries "command|error").
//
// This is easybib's real bibliography shape (easybib.js:205-242), minus the runs it adds afterwards.
// Seed (created by the gate): paragraph 0 = "ALPHA", paragraph 1 = "BRAVO".
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("para-tabs assert: " + message);
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 2,
        "seed must be 2 paragraphs, got " + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "ALPHA",
        "paragraph 0 text is " + JSON.stringify(doc.GetElement(0).GetText()));
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text is " + JSON.stringify(doc.GetElement(1).GetText()));

      // easybib: a detached paragraph, two custom tab stops, a literal tab, the caption, a soft break,
      // then the entry text.
      //
      // DEVIATION FROM THE BRIEF (reported, not hidden): easybib calls doc.InsertContent([p]). When
      // this slice shipped (slice 41) InsertContent was inline-only and carried NO paragraph
      // properties, so the gate proves the tab-stop write through Push -- appendParagraph creates a
      // genuinely new paragraph whose ParaTabStops UNO can read back. InsertContent now DOES carry the
      // detached paragraph's paraProps (slice 42 / MLR-55), proven separately by
      // tests/test_insert_content_props.py; Push remains a valid tab-stop owner here.
      var p = Api.CreateParagraph();
      assert(p.SetTabs([4320, 7200], ["center", "right"]) === p,
        "SetTabs returns the paragraph (MLR-54 divergence from upstream's boolean)");
      assert(p.AddTabStop() === p, "AddTabStop returns the paragraph (MLR-53)");
      assert(p.AddText("Bibliography") === p, "AddText returns the paragraph");
      assert(p.AddLineBreak() === p, "AddLineBreak returns the paragraph (MLR-53)");
      assert(p.AddText("entry") === p, "AddText returns the paragraph");

      // The tab-stop bag round-trips in twips, independent of the live document.
      var bag = p.GetParaPr().GetTabs();
      assert(bag.length === 2, "GetTabs must report 2 stops, got " + bag.length);
      assert(bag[0].Pos === 4320 && bag[0].Val === "center",
        "stop 0 is " + JSON.stringify(bag[0]));
      assert(bag[1].Pos === 7200 && bag[1].Val === "right",
        "stop 1 is " + JSON.stringify(bag[1]));

      // Upstream shape contract: unequal-length arrays answer FALSE with no throw (and no edit).
      assert(p.SetTabs([1], ["left", "right"]) === false,
        "a shape mismatch must answer false, not throw (upstream contract)");

      var inserted = doc.Push(p);
      assert(inserted === true, "Push returns true");
      assert(doc.GetElementsCount() === 3,
        "Push must append one paragraph, got " + doc.GetElementsCount());
      var pushed = doc.GetElement(2).GetText();
      assert(pushed === "\tBibliography\nentry",
        "pushed paragraph text is " + JSON.stringify(pushed));
      // The stops survive the push and are readable through the live paragraph's Pr.
      var live = doc.GetElement(2).GetParaPr().GetTabs();
      assert(live.length === 2, "the pushed paragraph must carry 2 stops, got " + live.length);
      assert(live[0].Pos === 4320 && live[0].Val === "center",
        "pushed stop 0 is " + JSON.stringify(live[0]));
      assert(live[1].Pos === 7200 && live[1].Val === "right",
        "pushed stop 1 is " + JSON.stringify(live[1]));

      // The single deliberate, observable, textual edit beyond the inserted paragraph.
      doc.GetElement(1).AddText("PASSED");
      assert(doc.GetElement(1).GetText() === "BRAVOPASSED",
        "marker did not land: " + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
