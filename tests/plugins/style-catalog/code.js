// Writer style-catalogue fixture. Reproduces the real styletemplates plugin's document side:
// doc.GetStyle(name) -> ApiStyle | null, doc.CreateStyle(name, "paragraph"|"run"), then mutating
// style.GetTextPr()/GetParaPr() and style.SetBasedOn(parent). The style object is the document's
// own named style; the shim keeps no registry, so every read/write resolves the name natively.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var doc = Api.GetDocument();

      // GetStyle: a missing name answers null (upstream), never a handle that fails later.
      if (doc.GetStyle("No Such Style") !== null) {
        throw new Error("GetStyle: a missing style must answer null");
      }

      // CreateStyle is idempotent: an existing style is returned, never recreated or re-typed.
      var heading = doc.CreateStyle("Heading 1", "paragraph");
      if (heading.GetName() !== "Heading 1" || heading.GetType() !== "paragraph") {
        throw new Error("CreateStyle(idempotent): " + heading.GetName() + "/" + heading.GetType());
      }

      // A new paragraph style with real character and paragraph formatting.
      var style = doc.CreateStyle("CV Heading", "paragraph");
      var textPr = style.GetTextPr();
      textPr.SetBold(true);
      textPr.SetColor(10, 20, 30);
      textPr.SetFontSize(20);
      var paraPr = style.GetParaPr();
      paraPr.SetJc("center");
      paraPr.SetKeepNext(true);

      // Read back through a fresh Get*Pr(): the value lives on the style, not in a shim-local bag.
      var readText = style.GetTextPr();
      if (readText.GetBold() !== true) {
        throw new Error("style GetBold readback: " + readText.GetBold());
      }
      var readPara = style.GetParaPr();
      if (readPara.GetJc() !== "center" || readPara.GetKeepNext() !== true) {
        throw new Error("style para readback: " + readPara.GetJc() + ", " + readPara.GetKeepNext());
      }

      // SetBasedOn: a paragraph style inherits from another paragraph style.
      if (style.SetBasedOn(heading) !== true) {
        throw new Error("SetBasedOn: expected true for a matching paragraph style");
      }
      // A character style cannot parent a paragraph style; upstream answers false, no native write.
      var run = doc.CreateStyle("CV Run", "run");
      if (run.GetType() !== "run" || style.SetBasedOn(run) !== false) {
        throw new Error("SetBasedOn: a run style must be refused as a paragraph parent");
      }

      Api.GetDocument().GetElement(0).AddText("PASSED");
    }, false, false);
  };
})();
