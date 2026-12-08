// Writer colour value-object fixture. Hooks-off build: every assertion runs INSIDE the command and
// throws on mismatch; only after all pass does the fixture colour the seed word and append the
// distinguishable marker "PASSED". The Python gate asserts the colour through UNO (CharColor), so a
// missing/wrong colour means an assertion threw or the value did not reach Writer.
//
// Seed (created by the gate): paragraph "AB" plain + " CD" where "CD" is the selected run to colour.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("color assert: " + message);
      }
      function rgbOf(color) {
        var rgb = color.GetRGB();
        return [rgb.r, rgb.g, rgb.b];
      }

      // Pure value object, independent of the document.
      var hex = Api.HexColor("#0A141E");
      assert(String(rgbOf(hex)) === "10,20,30", "HexColor.GetRGB, got " + rgbOf(hex));
      assert(hex.GetHex() === "#0A141E", "HexColor.GetHex, got " + hex.GetHex());
      assert(hex.GetClassType() === "color", "GetClassType");
      assert(hex.IsAutoColor() === false, "not auto");
      assert(Api.HexColor("zzz").GetHex() === "#000000", "unparsable hex -> black");
      assert(String(rgbOf(Api.RGB(10, 20, 30))) === "10,20,30", "Api.RGB round-trip");
      assert(Api.AutoColor().IsAutoColor() === true, "AutoColor");

      // Apply an ApiColor to the live selection through the 9.1+ SetColor(ApiColor) form, then read
      // it back with GetColor() -- the real vn-document-format / styletemplates path.
      var range = Api.GetDocument().GetRangeBySelect();
      assert(range && range.GetText() !== "", "a non-empty selection is required");
      var pr = Api.CreateTextPr().SetColor(hex);
      var readBack = pr.GetColor();
      assert(readBack !== null && readBack.GetHex() === "#0A141E", "GetColor on the Pr after SetColor");
      range.SetTextPr(pr);

      // The live selection now reports that colour through a fresh read.
      var live = Api.GetDocument().GetRangeBySelect().GetTextPr().GetColor();
      assert(live !== null && String(rgbOf(live)) === "10,20,30",
        "live GetColor after SetTextPr, got " + (live && rgbOf(live)));

      // One deliberate edit that also proves the command ran: append the marker.
      Api.GetDocument().GetElement(0).AddText("PASSED");
      return true;
    }, false, false);
  };
})();
