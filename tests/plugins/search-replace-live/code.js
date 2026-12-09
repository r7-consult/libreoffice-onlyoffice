// ApiDocument.SearchAndReplace() fixture. Proves the literal, case-sensitive whole-document
// replace that plugins call through UNO XReplaceable.replaceAll (SearchRegularExpression=false,
// SearchCaseSensitive=true). Hooks-off build: there is no LogTest reply, so every assertion runs
// INSIDE the command and throws on mismatch; only after all of them pass does the fixture append
// the marker "PASSED" as the one visible edit the Python gate observes through UNO.
//
// Assertions must be declared INSIDE the callback: callCommand evaluates the callback in a
// separate JS context, so plugin-scope helpers are not visible there (ReferenceError: expect).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) {
          throw new Error("search-replace assert: " + message);
        }
      }
      function bodyText(doc) {
        var parts = [];
        var paragraphs = doc.GetAllParagraphs();
        for (var i = 0; i < paragraphs.length; i++) {
          parts.push(paragraphs[i].GetText());
        }
        return parts.join("\n");
      }

      var doc = Api.GetDocument();

      // 1. The literal replace: "Ada Lovelace" -> "Grace Hopper", case-sensitive.
      doc.SearchAndReplace({
        searchString: "Ada Lovelace",
        replaceString: "Grace Hopper",
        matchCase: true
      });
      var afterReplace = bodyText(doc);
      assert(afterReplace.indexOf("Grace Hopper") >= 0,
        "body must contain 'Grace Hopper', got " + JSON.stringify(afterReplace));
      assert(afterReplace.indexOf("Ada Lovelace") < 0,
        "body must not contain 'Ada Lovelace', got " + JSON.stringify(afterReplace));

      // 2. A case-sensitive miss edits nothing: lowercase "ada" must not match "Grace Hopper"
      // (which has no "ada" at all) and must never produce "ZZZ".
      doc.SearchAndReplace({
        searchString: "ada",
        replaceString: "ZZZ",
        matchCase: true
      });
      var afterMiss = bodyText(doc);
      assert(afterMiss === afterReplace,
        "a case-sensitive miss changed the body: " + JSON.stringify(afterMiss));
      assert(afterMiss.indexOf("ZZZ") < 0,
        "the case-sensitive miss inserted ZZZ: " + JSON.stringify(afterMiss));

      // 3. The single deliberate edit the gate observes.
      var paragraphs = doc.GetAllParagraphs();
      paragraphs[paragraphs.length - 1].AddText("PASSED");
      return "ok";
    }, false, false);
  };
})();
