// Read-only permission gate fixture (slice 55 security regression).
//
// Declares ONLY document.read. It proves both directions of the gate:
//   * pure readers (GetAllContentControls, GetCurrentContentControl) SUCCEED under document.read;
//   * live-caret navigation (MoveCursorToContentControl, SelectContentControl) and PasteText are
//     REFUSED (PermissionDenied) because they need document.edit.
//
// A read-only grant cannot LogTest, so the fixture proves the readers *returned real data* by
// round-tripping their results into the gated calls' arguments: the host's denial line then encodes
// exactly what each reader returned (`SelectContentControl|cc1`, `MoveCursorToContentControl|cc1`,
// `PasteText|current=cc1`). This defeats a broken reader that answers `[]`/`undefined` yet still
// reaches the denials (the permission check runs before argument dispatch). The UNO oracle is the
// seeded control text UNCHANGED and the Undo stack EMPTY.
//
// Every call passes a callback (the ONLYOFFICE error path gives it `undefined` and never rejects
// unhandled - see request() in runtime.js).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Pure reader: must be allowed under document.read.
    Asc.plugin.executeMethod("GetAllContentControls", [], function (controls) {
      var ids = (controls || []).map(function (item) { return item.InternalId; });
      // Another pure reader: must also be allowed.
      Asc.plugin.executeMethod("GetCurrentContentControl", [], function (current) {
        // Live-caret navigation is edit-gated; the token argument encodes the reader result.
        Asc.plugin.executeMethod("MoveCursorToContentControl", [ids[0], true], function () {});
        Asc.plugin.executeMethod("SelectContentControl", [ids[0]], function () {});
        // Content edit: edit-gated; the payload encodes the second reader result.
        Asc.plugin.executeMethod("PasteText", ["current=" + current], function () {});
      });
    });
  };
})();
