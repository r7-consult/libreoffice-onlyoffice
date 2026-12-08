// CloseWindow fixture. Proves executeMethod("CloseWindow") hides the plugin panel and reports
// a truthy result to the plugin callback.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("CloseWindow", [], function (result) {
      Asc.scope.r = result;
      Asc.plugin.callCommand(function () {
        Api.GetActiveSheet().GetRange("A10").SetValue("closewindow=" + Asc.scope.r);
      });
    });
  };
})();
