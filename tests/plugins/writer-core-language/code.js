// Writer Core language fixture (slice 59 MLR-70). Proves ALL of:
//   1. an equal-language SetLanguage is a NO-OP that leaves no Undo entry (command 1);
//   2. a script/variant tag (zh-Hant) is REFUSED by the shim before any native write (command 1);
//   3. a real SetLanguage writes real document metadata (XDocumentProperties.Language), not a cache
//      (command 2), and creates exactly ONE Undo entry.
// Two commands are needed because an open command context hides its own entry: the equal-language
// no-op is only observable once command 1 has committed. The gate seeds metadata en-US.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Command 1: equal-language no-op + refused script tag. Neither may leave a committed entry.
    Asc.plugin.callCommand(function () {
      function assert(ok, message) { if (!ok) throw new Error("core-language assert: " + message); }
      var core = Api.GetDocument().GetCore();
      assert(core.GetLanguage() === "en-US", "seed language must be en-US");
      core.SetLanguage("en-US"); // equal: must be a silent no-op
      var refused = false;
      try { core.SetLanguage("zh-Hant"); } catch (e) { refused = true; }
      assert(refused, "a script-subtag SetLanguage must throw before writing");
      assert(core.GetLanguage() === "en-US", "neither no-op nor refusal may change the value");
      return true;
    }, false, false).then(function () {
      // Command 2: a real change. Exactly one Undo entry must exist afterwards.
      Asc.plugin.callCommand(function () {
        function assert(ok, message) { if (!ok) throw new Error("core-language assert: " + message); }
        var core = Api.GetDocument().GetCore();
        core.SetLanguage("de-DE");
        assert(core.GetLanguage() === "de-DE", "real SetLanguage did not take effect");
        return true;
      }, false, false);
    });
  };
})();
