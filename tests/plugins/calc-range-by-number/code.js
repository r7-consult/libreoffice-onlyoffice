// Calc GetRangeByNumber + close-script fixture. Mirrors the shape three real plugins use:
//   num2word  (scripts/num2word.js:127)  -> callCommand built from GetActiveCell().GetRow()/GetCol()
//   fixer     (scripts/fixer.js:86-88)   -> GetRangeByNumber(row, col).SetValue(...) and col + 1
//   symboltable                          -> same active-cell -> GetRangeByNumber write
// and the ONLYOFFICE lifecycle they rely on: Asc.plugin.executeCommand("close", script) runs `script`
// as the edit and THEN closes the panel (plugin_base_api.js:402-421).
//
// GetRangeByNumber is ZERO-based upstream while GetRow()/GetCol() are 1-based (MLR-58), so from the
// active cell A1 (GetRow()=1, GetCol()=1) GetRangeByNumber(row, col) is B2 and GetRangeByNumber(row+1,
// col) is B3. A host that "helpfully" added one would land B3/B4 and this fixture fails on the exact
// addresses. The "@" text format the fixer also uses is NOT supported by the native number-format op
// (MLR-32: only the seven pinned date codes apply), so this fixture ASSERTS that it is refused rather
// than pretending the fixer runs end to end.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // 1. Read-only addressing proof: GetRangeByNumber builds the exact A1 address. No write, no Undo.
    Asc.plugin.callCommand(function () {
      function expect(condition, message) {
        if (!condition) {
          throw new Error(message);
        }
      }
      var sheet = Api.GetActiveSheet();
      expect(sheet.GetName() === "Sheet1", "GetName() = " + JSON.stringify(sheet.GetName()));
      // Zero-based: (0,0) is A1, (1,1) is B2, (9,26) is AA10.
      expect(sheet.GetRangeByNumber(0, 0).GetAddress() === "A1",
        "GetRangeByNumber(0,0) = " + sheet.GetRangeByNumber(0, 0).GetAddress());
      expect(sheet.GetRangeByNumber(1, 1).GetAddress() === "B2",
        "GetRangeByNumber(1,1) = " + sheet.GetRangeByNumber(1, 1).GetAddress());
      expect(sheet.GetRangeByNumber(9, 26).GetAddress() === "AA10",
        "GetRangeByNumber(9,26) = " + sheet.GetRangeByNumber(9, 26).GetAddress());
      // The active cell A1 reports 1-based row/col; feeding them back is one row/col down-right (MLR-58).
      var active = sheet.GetActiveCell();
      var row = active.GetRow();
      var col = active.GetCol();
      expect(row === 1 && col === 1, "active A1 GetRow/GetCol = " + row + "/" + col);
      expect(sheet.GetRangeByNumber(row, col).GetAddress() === "B2",
        "GetRangeByNumber(row,col) = " + sheet.GetRangeByNumber(row, col).GetAddress());
      // Reading it back is 1-based: GetRangeByNumber(1,1).GetRow() === 2.
      expect(sheet.GetRangeByNumber(1, 1).GetRow() === 2, "GetRow() round-trip");
      // Invalid indexes throw before any native call.
      var refused = false;
      try { sheet.GetRangeByNumber(-1, 0); } catch (error) { refused = /non-negative integer/.test(String(error)); }
      expect(refused, "GetRangeByNumber must refuse a negative index");
      // An unsupported code is still refused rather than silently applied (MLR-32); "@" itself is
      // supported as of MLR-60 and is proven by tests/plugins/calc-number-format-text.
      var fmtRefused = false;
      try { sheet.GetRangeByNumber(0, 0).SetNumberFormat("0.00"); } catch (error) { fmtRefused = /unsupported number format code/.test(String(error)); }
      expect(fmtRefused, "SetNumberFormat('0.00') must be refused (MLR-32)");
      return "ok";
    }, false, false);

    // 2. The real edit, delivered exactly as num2word/fixer/symboltable do: a raw script on the
    //    "close" channel. The panel closes only after the script commits as one Undo.
    var command = "";
    command += "var oSheet = Api.GetActiveSheet();";
    command += "var active = oSheet.GetActiveCell();";
    command += "var row = active.GetRow();";
    command += "var col = active.GetCol();";
    command += "oSheet.GetRangeByNumber(row, col).SetValue('RBCELL');";
    command += "oSheet.GetRangeByNumber(row + 1, col).SetValue('RBNEXT');";
    command += "oSheet.GetRangeByNumber(row, col + 1).SetValue('RBCOL');";
    window.Asc.plugin.info.recalculate = true;
    window.Asc.plugin.executeCommand("close", command);
  };
})();
