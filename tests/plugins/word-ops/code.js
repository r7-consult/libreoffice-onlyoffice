// executeMethod("GetCurrentWord") then ("ReplaceCurrentWord"): the word the host reads at the caret is
// upper-cased and written back through ReplaceCurrentWord. The observable result is a document effect
// (the caret word becomes upper-case and the rest of the line is untouched), so the Python gate can prove
// BOTH members through UNO without any log-only probe: a wrong read (empty, or the whole line) or a wrong
// replaced span changes the final text and fails.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetCurrentWord", [], function (word) {
      if (typeof word !== "string" || word.length === 0) {
        throw new Error("GetCurrentWord returned " + JSON.stringify(word));
      }
      Asc.plugin.executeMethod("ReplaceCurrentWord", [word.toUpperCase()], function (ok) {
        if (ok !== true) {
          throw new Error("ReplaceCurrentWord returned " + JSON.stringify(ok));
        }
        var out = document.getElementById("out");
        if (out) out.textContent = "done";
      });
    });
  };
})();
