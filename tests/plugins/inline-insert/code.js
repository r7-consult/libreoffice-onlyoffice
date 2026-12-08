// Writer fixture for the real upstream InsertContent(content, isInline) signature. ai's library.js and
// marinamoji's composerHandoff.js call `doc.InsertContent([paragraph], true)`; before slice 15 the shim
// threw on the extra argument (TypeError: expected one detached paragraph), so those plugins failed.
// This uses the SAME shape (detached paragraph + bold run, 2nd arg true) and leaves the result in the
// document for the Python gate to assert through UNO. Hooks-off: no LogTest; a shim error surfaces as a
// host.log "command|error" line instead of a reply.
(function () {
  "use strict";
  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var run = Api.CreateRun().SetBold(true);
      run.AddText("INLINE");
      var paragraph = Api.CreateParagraph();
      paragraph.AddElement(run);
      // The optional 2nd boolean is what upstream plugins pass; it must be accepted, not throw.
      Api.GetDocument().InsertContent([paragraph], true);
      return run.GetText();
    }, false, false);
  };
})();
