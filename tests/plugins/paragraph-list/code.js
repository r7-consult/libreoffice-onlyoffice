// ApiDocument.GetAllParagraphs() / GetCurrentParagraph() fixture. Hooks-off build: there is no
// LogTest reply, so every read assertion runs INSIDE the command and throws on mismatch; only after
// all of them pass does the fixture append the marker "PASSED" to the CURRENT paragraph. The Python
// gate then reads the document through UNO.
//
// Seed (created by the gate): paragraphs "ALPHA", "BETA", "GAMMA" with the selection spanning from
// inside "BETA" to inside "GAMMA", so the current paragraph must be "BETA" (upstream uses the
// selection start).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("list assert: " + message);
      }
      var doc = Api.GetDocument();

      var all = doc.GetAllParagraphs();
      assert(Array.isArray(all), "GetAllParagraphs must return an array");
      assert(all.length === doc.GetElementsCount(),
        "GetAllParagraphs length " + all.length + " != GetElementsCount " + doc.GetElementsCount());
      assert(all.length === 3, "three body paragraphs, got " + all.length);
      var texts = [];
      for (var i = 0; i < all.length; i++) {
        assert(all[i].GetClassType() === "paragraph", "element " + i + " is a paragraph");
        assert(all[i].GetText() === doc.GetElement(i).GetText(),
          "GetAllParagraphs[" + i + "] must equal GetElement(" + i + ")");
        texts.push(all[i].GetText());
      }
      assert(texts[0] === "ALPHA" && texts[1] === "BETA" && texts[2] === "GAMMA",
        "paragraph order, got " + JSON.stringify(texts));

      // Current paragraph: the selection starts inside "BETA" and ends inside "GAMMA".
      var current = doc.GetCurrentParagraph();
      assert(current !== null, "GetCurrentParagraph must not be null inside a paragraph");
      assert(current.GetClassType() === "paragraph", "current paragraph class");
      assert(current.GetText() === "BETA",
        "current paragraph must be the one the selection starts in, got " + JSON.stringify(current.GetText()));

      // One deliberate edit: the only reason the document may change in this gate.
      current.AddText("PASSED");
      return true;
    }, false, false);
  };
})();
