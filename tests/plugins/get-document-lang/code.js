// GetDocumentLang fixture. Proves executeMethod("GetDocumentLang") reports the document's
// language as an exact BCP-47 string (e.g. "fr-FR"), which upstream Speech Recognition and AI
// summarization compare against literal option values.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetDocumentLang", [], function (lang) {
      Asc.scope = { lang: String(lang) };
      Asc.plugin.callCommand(function () {
        Api.GetActiveSheet().GetRange("A10").SetValue("lang=" + Asc.scope.lang);
        return "done";
      });
    });
  };
})();
