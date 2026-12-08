// Writer Text Highlighter Apply fixture (slice 59). Mirrors the pinned ONLYOFFICE plugin's exact
// receiver sequence from texthighlighter/scripts/code.js:152-199:
//
//   const core = doc.GetCore();
//   core.SetLanguage("fr-FR");
//   const language = core.GetLanguage();
//   const range = doc.GetRangeBySelect();
//   const textPr = Api.CreateTextPr();
//   textPr.SetHighlight(Asc.scope.hlColor);
//   if (range && range.GetText && range.GetText() !== "") range.SetTextPr(textPr);
//   else doc.Search(term, caseSens).forEach(r => r.SetTextPr(textPr));
//
// The gate seeds body "Alpha beta Alpha gamma alpha" plus a header "Alpha in header", an existing
// highlight on one span, shading, and document metadata en-US. With a collapsed selection the plugin
// takes the SEARCH branch and highlights every body hit yellow while setting the metadata to fr-FR.
// The test then asserts, via UNO: the exact per-character CharHighlight vector, that shading/foreground/
// header are untouched, and that ONE host Undo restores BOTH the highlight and the metadata (the latter
// only works because the host registers a command-owned XUndoAction -- LO records none by itself), then
// that Redo replays both. This fixture does NOT hide a revert; the test drives the same manager->undo()
// that the plugin's executeMethod("Undo") calls.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.scope.hlColor = "yellow";
    Asc.scope.lastTerm = "Alpha";
    Asc.scope.caseSens = false; // ignore case, like the plugin's default checkbox

    Asc.plugin.callCommand(function () {
      function assert(ok, message) { if (!ok) throw new Error("text-highlighter assert: " + message); }
      var doc = Api.GetDocument();

      var core = doc.GetCore();
      core.SetLanguage("fr-FR");
      var language = core.GetLanguage();
      assert(language === "fr-FR", "GetCore().GetLanguage() must report fr-FR, got " + JSON.stringify(language));

      var range = doc.GetRangeBySelect();
      var textPr = Api.CreateTextPr();
      textPr.SetHighlight(Asc.scope.hlColor);

      var applied;
      if (range && range.GetText && range.GetText() !== "") {
        range.SetTextPr(textPr);
        applied = -1; // selection branch marker
      } else {
        var results = doc.Search(Asc.scope.lastTerm, Asc.scope.caseSens);
        for (var i = 0; i < results.length; i++) { results[i].SetTextPr(textPr); }
        applied = results.length;
      }
      Asc.scope.applied = applied;
      return applied;
    }, false, false);
  };
})();
