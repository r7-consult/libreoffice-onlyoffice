// onTargetPositionChanged fixture. Proves Asc.plugin.attachEditorEvent("onTargetPositionChanged")
// reaches a real LibreOffice selection change: each delivered event increments a counter cell.
//
// Upstream Quick Translator (plugin.js:818) and Originality (selection-watcher.js:63) call this and
// then re-read the selection inside the handler, so an empty payload is honest.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.scope.count = 0;
    // The handler must stay a plain function: it runs on this page, not inside callCommand.
    Asc.plugin.attachEditorEvent("onTargetPositionChanged", function () {
      Asc.scope.count += 1;
      var n = Asc.scope.count;
      // Report the running count so the gate can prove delivery happened more than once.
      Asc.plugin.callCommand(function () {
        Api.GetActiveSheet().GetRange("A1").SetValue("events=" + Asc.scope.count);
      });
    });
  };
})();
