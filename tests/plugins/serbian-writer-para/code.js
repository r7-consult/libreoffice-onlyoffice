// Synthetic fixture following the pinned Serbian Text Converter's Writer method sequence.
// Uppercase makes edits observable and expands ß so the gate can exercise a length mismatch.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetSelectedText",
      [{ Numbering: false, Math: false, ParaSeparator: "\r", NewLineSeparator: "\n", TabSymbol: "\t" }],
      function (selected) {
        if (typeof selected !== "string" || selected === "") return;
        var converted = selected.split("\r").map(function (part) { return part.toUpperCase(); });
        Asc.plugin.executeMethod("ReplaceTextSmart", [converted, "\t", "\n"], function (done) {
          // A refusal returns undefined and logs the method error. Both paths must finish.
          if (done === true || done === undefined) Asc.plugin.executeCommand("close", "");
        });
      });
  };
})();
