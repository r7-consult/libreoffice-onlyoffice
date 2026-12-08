(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      // Seed paragraph "First" is the document's first body paragraph.
      var paragraph = Api.GetDocument().GetElement(0);

      // SetSpacingLine: 360 twips exact -> Writer ParaLineSpacing Mode=FIX Height=635 (1/100 mm).
      paragraph.SetSpacingLine(360, "exact");
      // KeepNext -> ParaKeepTogether=true ; KeepLines -> ParaSplit=false.
      paragraph.SetKeepNext(true);
      paragraph.SetKeepLines(true);
      // OutlineLvl(2) -> Writer OutlineLevel=2.
      paragraph.SetOutlineLvl(2);

      // Read back through GetParaPr() -- the shim must round-trip what was set.
      var pr = paragraph.GetParaPr();
      if (pr.GetSpacingLineRule() !== "exact" || pr.GetSpacingLineValue() !== 360) {
        throw new Error("SpacingLine readback: " + pr.GetSpacingLineRule() + ", " + pr.GetSpacingLineValue());
      }
      if (pr.GetKeepNext() !== true || pr.GetKeepLines() !== true) {
        throw new Error("Keep readback: " + pr.GetKeepNext() + ", " + pr.GetKeepLines());
      }
      if (pr.GetOutlineLvl() !== 2) {
        throw new Error("OutlineLvl readback: " + pr.GetOutlineLvl());
      }
      paragraph.AddText("PASSED");
    }, false, false);
  };
})();
