// Preference isolation fixture. Each plugin page gets its own browser session with a per-document
// session key, so WebKit is given a per-document base data directory (src/webhost_linux.cxx).
// localStorage is scoped by origin inside that data directory, so a second document must not see
// the first document's stored preference.
//
// On init it runs one command that:
//   A1 = the stored preference before this page wrote it ("absent" only when the store is empty)
//   B1 = this page's own token (proves the page really ran)
//   C1 = the stored preference AFTER writing this page token; it must equal B1, which proves the
//        store is writable and readable in the same document (a broken store would leave A1="absent"
//        in every document and make the cross-document assertion pass vacuously)
(function () {
  "use strict";

  var KEY = "ph.pref";
  var pageToken = "page-" + Math.random().toString(36).slice(2) + "-" + Date.now();

  Asc.plugin.init = function () {
    // localStorage lives in the page's JS world; callCommand runs in the native QuickJS realm,
    // which has no window. Read/write the store here and hand the values to the command.
    var previous = window.localStorage.getItem(KEY);
    window.localStorage.setItem(KEY, pageToken);
    // Read back in the page (not the command realm) and require the write to be visible.
    var readBack = window.localStorage.getItem(KEY);
    Asc.scope.previous = previous === null ? "absent" : String(previous);
    Asc.scope.token = pageToken;
    Asc.scope.readBack = readBack === pageToken ? pageToken : "store-broken";
    Asc.plugin.callCommand(function () {
      var sheet = Api.GetActiveSheet();
      sheet.GetRange("A1").SetValue(Asc.scope.previous);
      sheet.GetRange("B1").SetValue(Asc.scope.token);
      sheet.GetRange("C1").SetValue(Asc.scope.readBack);
      return "done";
    }).catch(function () {
      // A failed command leaves A1 empty; the live gate then times out and reports it.
    });
  };
})();
