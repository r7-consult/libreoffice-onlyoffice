// Writer floating-image fixture. Reproduces the pinned OnlyDraw Word insertion
// (content/onlydraw/scripts/code.js:955-970, and the same shape at :908-914, :856-862):
//   oParagraph = Api.CreateParagraph();
//   oImage = Api.CreateImage(sUrl, 40*36000, 40*36000);
//   oImage.SetWrappingStyle("inFront");
//   oParagraph.AddDrawing(oImage);
//   oDocument.InsertContent([oParagraph]);
// OnlyDraw inserts a 40x40 mm signature/stamp that must sit IN FRONT of the page text: the text
// keeps its line layout and the image overlaps it. This fixture inserts ONLY that floating image;
// the gate measures both the anchored properties AND that the following paragraph does not move,
// and calibrates the layout oracle with a direct inline insert so the assertion is not vacuous.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      // callCommand serialises this function, so every value must be defined INSIDE it.
      var PNG = "data:image/png;base64," +
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8AAAwAB/wF/8xQAAAAASUVORK5CYII=";
      // 40 mm at 36000 EMU/mm, exactly as OnlyDraw sizes its stamp.
      var EMU = 40 * 36000;
      var oDocument = Api.GetDocument();
      var oImage = Api.CreateImage(PNG, EMU, EMU);
      // Upstream returns a boolean; a false answer here means the style was refused.
      var bSet = oImage.SetWrappingStyle("inFront");
      var oParagraph = Api.CreateParagraph();
      oParagraph.AddDrawing(oImage);
      oDocument.InsertContent([oParagraph]);
      return String(bSet); // "true"
    }, false, false);
  };
})();
