// Writer inline image fixture. Reproduces the pinned adobephotoeditor word branch
// (archive/adobephotoeditor/scripts/photoeditor.js:113-127):
//   oParagraph = Api.CreateParagraph();
//   oImage = Api.CreateImage(sUrl, nEmuWidth, nEmuHeight);
//   oParagraph.AddDrawing(oImage);
//   oDocument.InsertContent([oParagraph]);
// sUrl is a small PNG data: URL; the EMU size is a 96x96 px image (96/96*914400 = 914400 EMU).
// The gate proves the visible result through UNO: one inline AS_CHARACTER frame between the seed
// text, sized within tolerance, surrounding text intact, and one Undo removes it.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      // callCommand serialises this function, so every value must be defined INSIDE it.
      var PNG = "data:image/png;base64," +
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8AAAwAB/wF/8xQAAAAASUVORK5CYII=";
      // 96 px at 96 dpi, in EMU: (px / 96) * 914400.
      var EMU = 914400;
      var oDocument = Api.GetDocument();
      var oParagraph = Api.CreateParagraph();
      var oImage = Api.CreateImage(PNG, EMU, EMU);
      oParagraph.AddDrawing(oImage);
      oDocument.InsertContent([oParagraph]);
      return "inserted";
    }, false, false);
  };
})();
