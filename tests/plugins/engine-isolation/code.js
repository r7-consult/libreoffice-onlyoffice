// Engine isolation fixture. The page token is per page (per document). The QuickJS realm used by
// callCommand is per session, so a second document must see globalThis.__phRealmToken as absent
// even though it uses the same plugin id.
//
// On init it runs one command that:
//   A1 = previous realm token ("absent" on the first command of a fresh realm, else the foreign value)
//   B1 = this page's own token (proves the page really ran)
(function () {
  "use strict";

  var pageToken = "page-" + Math.random().toString(36).slice(2) + "-" + Date.now();

  Asc.plugin.init = function () {
    Asc.scope.token = pageToken;
    Asc.plugin.callCommand(function () {
      var previous = globalThis.__phRealmToken;
      globalThis.__phRealmToken = Asc.scope.token;
      var sheet = Api.GetActiveSheet();
      sheet.GetRange("A1").SetValue(previous === undefined ? "absent" : String(previous));
      sheet.GetRange("B1").SetValue(Asc.scope.token);
      return "done";
    }).catch(function () {
      // A failed command leaves A1 empty; the live gate then times out and reports it.
    });
  };
})();
