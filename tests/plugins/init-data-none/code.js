// initDataType:"none" differential control (same write shape as init-data-text). Mirrors the pinned num2word write shape byte-for-byte in structure
// (num2word.js:115-130): init(text) stores the handshake payload, then a close script writes one row
// below the active cell with GetActiveCell().GetRow()/GetCol() -> GetRangeByNumber(row + 1, col).
// With A1 active that is B3 (GetRow/GetCol are 1-based, GetRangeByNumber is 0-based; MLR-58).
// The gate asserts B3=="zero" through UNO: only a non-text initDataType may send "".
(function () {
  "use strict";
  var number = "";
  Asc.plugin.init = function (text) {
    number = (text === undefined || text === null) ? "" : String(text);
    var word = { "12": "twelve", "": "zero", "7": "seven" }[number] || ("unknown:" + number);
    Asc.plugin.executeCommand("close",
      "var oSheet = Api.GetActiveSheet();" +
      "var active = oSheet.GetActiveCell();" +
      "var row = active.GetRow();" +
      "var col = active.GetCol();" +
      "oSheet.GetRangeByNumber(row + 1, col).SetValue('" + word + "');");
  };
})();
