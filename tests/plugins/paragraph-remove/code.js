// Writer paragraph-element removal fixture. Mirrors textcleaner/zhipu (read every run, then
// `para.RemoveAllElements()` and re-add runs with their formatting) and zotero
// (`para.RemoveElement(n)` when a link is stale). The Python gate asserts the visible result through
// UNO: the replaced text, the preserved character properties, one Undo action, and that a refused
// index edited nothing.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      var doc = Api.GetDocument();
      var para = doc.GetElement(0);

      // 1. RemoveAllElements() then rebuild: "ABCD" -> "XYCD" keeping CD bold.
      var runs = [];
      var count = para.GetElementsCount();
      for (var i = 0; i < count; i++) {
        var run = para.GetElement(i);
        if (run) {
          runs.push({ text: run.GetText(), bold: run.GetTextPr().GetBold() });
        }
      }
      if (count !== 2) {
        throw new Error("expected 2 run portions, got " + count);
      }
      if (runs[0].text !== "AB" || runs[0].bold !== false
          || runs[1].text !== "CD" || runs[1].bold !== true) {
        throw new Error("unexpected seed runs: " + JSON.stringify(runs));
      }

      if (para.RemoveAllElements() !== true) {
        throw new Error("RemoveAllElements must return true");
      }
      if (para.GetElementsCount() !== 1 || para.GetText() !== "") {
        throw new Error("RemoveAllElements must leave one empty run, got "
          + para.GetElementsCount() + " / " + JSON.stringify(para.GetText()));
      }

      var first = Api.CreateRun().SetBold(runs[0].bold).AddText("XY");
      var second = Api.CreateRun().SetBold(runs[1].bold).AddText(runs[1].text);
      if (para.AddElement(first) !== true || para.AddElement(second) !== true) {
        throw new Error("AddElement after RemoveAllElements failed");
      }
      if (para.GetText() !== "XYCD") {
        throw new Error("rebuilt paragraph is " + JSON.stringify(para.GetText()));
      }

      // 2. RemoveElement(n) on a live paragraph, then a refused index that must edit nothing.
      var before = para.GetText();
      if (para.RemoveElement(99) !== false) {
        throw new Error("an out-of-range RemoveElement must return false");
      }
      if (para.GetText() !== before) {
        throw new Error("a refused RemoveElement edited the paragraph: "
          + JSON.stringify(para.GetText()));
      }
      if (para.RemoveElement(0) !== true) {
        throw new Error("RemoveElement(0) must return true");
      }
      if (para.GetText() !== "CD") {
        throw new Error("RemoveElement(0) left " + JSON.stringify(para.GetText()));
      }

      // 3. The single deliberate edit the gate observes.
      para.AddText("PASSED");
      return "ok";
    }, false, false);
  };
})();
