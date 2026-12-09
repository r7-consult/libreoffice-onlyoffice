// Calc SetFontName fixture. Mirrors symboltable's cell branch exactly
// (scripts/symboltable.js:512-520): from the active cell it calls
//   GetRangeByNumber(row, col).SetFontName(font)
//   GetRangeByNumber(row, col).SetValue(text)
// inside ONE raw script passed to Asc.plugin.executeCommand("close", script).
// symboltable was blocked only by SetFontName; GetRangeByNumber and the close
// channel already land (MLR-58 / slice 44).
(function () {
  "use strict";

  var FONT = "Liberation Mono";
  var TEXT = "FONTCELL";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var sheet = Api.GetActiveSheet();
      // Refusals happen before any native edit: an empty name and a non-string are TypeError.
      var emptyRefused = false;
      try { sheet.GetRangeByNumber(0, 0).SetFontName(""); } catch (e) { emptyRefused = /nonempty font name/.test(String(e)); }
      if (!emptyRefused) throw new Error("SetFontName must refuse an empty name");
      var typeRefused = false;
      try { sheet.GetRangeByNumber(0, 0).SetFontName(1); } catch (e) { typeRefused = /nonempty font name/.test(String(e)); }
      if (!typeRefused) throw new Error("SetFontName must refuse a non-string");
      return "ok";
    }, false, false);

    var command = "";
    command += "var oSheet = Api.GetActiveSheet();";
    command += "var active = oSheet.GetActiveCell();";
    command += "var row = active.GetRow();";
    command += "var col = active.GetCol();";
    command += "oSheet.GetRangeByNumber(row, col).SetFontName('" + FONT + "');";
    command += "oSheet.GetRangeByNumber(row, col).SetValue('" + TEXT + "');";
    window.Asc.plugin.info.recalculate = true;
    window.Asc.plugin.executeCommand("close", command);
  };
})();
