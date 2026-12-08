(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var paragraph = Api.GetDocument().GetElement(0);
      paragraph.SetJc("center");
      paragraph.SetSpacingAfter(240);
      var props = paragraph.GetParaPr();
      if (props.GetJc() !== "center" || props.GetSpacingAfter() !== 240) {
        throw new Error("Paragraph property readback: " + props.GetJc() + ", " + props.GetSpacingAfter());
      }
      paragraph.AddText("PASSED");
    }, false);
  };
})();
