// VersionProbe fixture. Proves the three executeMethod answers the upstream
// Typograf/translator family branches on, AND that Api.ReplaceTextSmart now
// works in Writer (it returns a version string, so those plugins take the
// ReplaceTextSmart path instead of the PasteText fallback).
//
// The reported values are written into the document (Calc cells / the Writer
// selection) so the gate needs no test hooks.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetVersion", [], function (version) {
      Asc.plugin.executeMethod("GetSelectionType", [], function (selectionType) {
        Asc.scope = {
          version: typeof version === "string" ? version : "<" + typeof version + ">",
          selectionType: typeof selectionType === "string" ? selectionType : "<" + typeof selectionType + ">",
          calc: (Asc.plugin.info || {}).editorType === "cell"
        };
        Asc.plugin.callCommand(function () {
          var report = "version=" + Asc.scope.version + " sel=" + Asc.scope.selectionType;
          if (Asc.scope.calc) {
            var sheet = Api.GetActiveSheet();
            // Report first: ReplaceTextSmart consumes the live selection, so
            // writing C1/D1 afterwards must run on an already-replaced sheet.
            sheet.GetRange("C1").SetValue(report);
            // The gate selects B3:C3 before the deck opens, so ReplaceTextSmart
            // must write one string per selected cell in row-major order.
            var applied = Api.ReplaceTextSmart(["SMART-1", "SMART-2"], "\t", "\r");
            sheet.GetRange("D1").SetValue("applied=" + (applied === true));
            return "done";
          }
          // Writer: ReplaceTextSmart replaces the live selection with the
          // report text, so the document itself is the observable result.
          Api.ReplaceTextSmart([report], "\t", "\r");
          return "done";
        });
      });
    });
  };
})();
