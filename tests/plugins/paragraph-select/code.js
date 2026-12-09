// ApiParagraph.Select() fixture. Hooks-off build: there is no LogTest reply, so every assertion runs
// INSIDE the command and throws on mismatch. Only after they pass does the fixture append the single
// observable marker "PASSED" to the LAST paragraph. The Python gate then reads the document through UNO:
// the view selection must now cover paragraph 1 ("BRAVO"), the three paragraphs must survive, and the
// only Undo action must be the marker edit (Select itself is not an edit).
//
// Seed (created by the gate): paragraphs "ALPHA", "BRAVO", "CHARLIE" with the caret inside "ALPHA".
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("select assert: " + message);
      }
      var doc = Api.GetDocument();

      // 1. Select paragraph 1 -> the document selection covers it and it becomes current.
      var p1 = doc.GetElement(1);
      var selected = p1.Select();
      assert(selected === true, "Select() must return true, got " + JSON.stringify(selected));

      // 2. GetCurrentParagraph follows the new selection: it must now be "BRAVO".
      var cur = doc.GetCurrentParagraph();
      assert(cur !== null && cur !== undefined, "GetCurrentParagraph must not be null after Select()");
      assert(cur.GetText() === "BRAVO",
        "current paragraph must follow the selection to BRAVO, got " + JSON.stringify(cur.GetText()));

      // 3. Sanity: the selected paragraph's own text is unchanged.
      assert(doc.GetElement(1).GetText() === "BRAVO",
        "paragraph 1 text changed: " + JSON.stringify(doc.GetElement(1).GetText()));

      // 4. The single deliberate edit the gate observes.
      doc.GetElement(2).AddText("PASSED");
      return true;
    }, false, false);
  };
})();
