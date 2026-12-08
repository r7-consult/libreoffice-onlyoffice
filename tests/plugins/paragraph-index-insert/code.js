// Writer fixture for the real upstream AddElement(element, nPos) signature on a LIVE paragraph. Upstream
// (word/apiBuilder.js:11484) splices the run BEFORE the child at index nPos (`Add_ToContent`), while
// `nPos` undefined appends. Before slice 16 the shim threw "can only add a run to a detached paragraph".
// This seeds two portions "AB" (plain) and "CD" (underlined) so nPos=1 lands between them, then inserts a
// bold "XY" at index 1 and leaves the result for the Python gate to assert through UNO. Hooks-off: a shim
// error surfaces as a host.log "command|error" line instead of a reply.
(function () {
  "use strict";
  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var doc = Api.GetDocument();
      var paragraph = doc.GetElement(0);
      var run = Api.CreateRun().SetBold(true);
      run.AddText("XY");
      // Numeric 2nd arg = child index; must insert BETWEEN "AB" and "CD", not append.
      var ok = paragraph.AddElement(run, 1);
      return String(ok);
    }, false, false);
  };
})();
