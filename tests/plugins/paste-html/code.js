// PasteHtml fixture. Proves executeMethod("PasteHtml", [html]) inserts a formatted fragment into
// Writer without the system clipboard, as a single Undo action. The Python gate reads the
// document text and character weight back through UNO, so the fixture only needs to paste.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("PasteHtml", ["<b>Hello</b> world"], function () {
      // No-op: the gate observes the document directly.
    });
  };
})();
