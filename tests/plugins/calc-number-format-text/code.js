// Calc SetNumberFormat("@") fixture. Mirrors fixer's real currency script exactly
// (scripts/fixer.js:84-91): from the active cell it writes, per currency key,
//   GetRangeByNumber(row, col).SetValue(key);
//   GetRangeByNumber(row, col + 1).SetNumberFormat("@");   // text format BEFORE the rate
//   GetRangeByNumber(row, col + 1).SetValue(rate);
//   ++row;
// all inside ONE raw script passed to Asc.plugin.executeCommand("close", script).
// fixer applies "@" so a rate like "1.2345" is stored as literal text, not coerced to a number.
// Before MLR-60 the native SetNumberFormat op accepted only the seven pinned date codes, so this
// exact line threw and fixer's whole command aborted. The "@" support is what this gate proves.
(function () {
  "use strict";

  var KEYS = ["EUR", "USD"];
  var RATES = ["1.2345", "0.9876"];

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function expect(condition, message) {
        if (!condition) {
          throw new Error(message);
        }
      }
      var sheet = Api.GetActiveSheet();
      // This preflight makes NO edit, so it adds no Undo action: the positive "@" proof is the
      // document readback in the Python gate, never a reply. Only the refusals are asserted here.
      // A non-date, non-text code is still refused rather than silently applied (MLR-32/MLR-60).
      var refused = false;
      try { sheet.GetRangeByNumber(0, 0).SetNumberFormat("0.00"); } catch (error) { refused = /unsupported number format code/.test(String(error)); }
      expect(refused, "SetNumberFormat('0.00') must be refused");
      // A non-string is a shim TypeError before any native call.
      var typeRefused = false;
      try { sheet.GetRangeByNumber(0, 0).SetNumberFormat(1); } catch (error) { typeRefused = /expected one format string/.test(String(error)); }
      expect(typeRefused, "SetNumberFormat(1) must be a TypeError");
      return "ok";
    }, false, false);

    var command = "";
    command += "var oSheet = Api.GetActiveSheet();";
    command += "var active = oSheet.GetActiveCell();";
    command += "var row = active.GetRow();";
    command += "var col = active.GetCol();";
    for (var i = 0; i < KEYS.length; ++i) {
      command += "oSheet.GetRangeByNumber(row, col).SetValue('" + KEYS[i] + "');";
      command += "oSheet.GetRangeByNumber(row, col + 1).SetNumberFormat('@');";
      command += "oSheet.GetRangeByNumber(row, col + 1).SetValue('" + RATES[i] + "');";
      command += "++row;";
    }
    window.Asc.plugin.info.recalculate = true;
    window.Asc.plugin.executeCommand("close", command);
  };
})();
