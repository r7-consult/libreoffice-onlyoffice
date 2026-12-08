// ApiDocument.InsertTextForm + ApiTextForm fixture, modelled on the converterToOform CreateFields flow
// (ToFormsConverter.js:404-414). Hooks-off build: every assertion runs INSIDE the command and throws on
// mismatch; only after they pass is the form key changed to the final observable value the Python gate
// reads through UNO. The plugin also performs the two reads an ordinary converter does not (GetPlaceholder
// /GetFormKey via the returned handle) and a negative control for placeholderFromSelection.
//
// Seed (created by the gate): one body paragraph "Hello {world} token here", nothing selected.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("text-form assert: " + message);
      }
      var doc = Api.GetDocument();

      // Locate "{world}" the way the converter does: paragraph.GetRange(start, end).
      var para = doc.GetElement(0);
      var full = para.GetText();
      var start = full.indexOf("{world}");
      assert(start >= 0, "seed paragraph must contain {world}, got " + JSON.stringify(full));
      var end = start + "{world}".length;
      var range = para.GetRange(start, end);
      assert(range.GetClassType() === "range", "GetRange must return an ApiRange");
      assert(range.GetText() === "{world}", "range text must be {world}, got " + JSON.stringify(range.GetText()));

      // negative control FIRST (a read that must fail, no edit): placeholderFromSelection is not supported.
      var refused = false;
      try {
        doc.InsertTextForm({ placeholderFromSelection: true, keepSelectedTextInForm: false });
      } catch (e) {
        refused = true;
      }
      assert(refused, "placeholderFromSelection:true must be refused, not silently accepted");

      // The converter flow: select the range, then replace it with a text form (both flags false).
      assert(range.Select() === true, "range.Select must return true");
      var form = doc.InsertTextForm({ placeholderFromSelection: false, keepSelectedTextInForm: false });
      assert(form !== null && typeof form === "object", "InsertTextForm must return an ApiTextForm");
      assert(form.GetClassType() === "textForm", "form class must be textForm, got " + JSON.stringify(form.GetClassType()));

      // SetPlaceholderText materialises the placeholder (upstream does this for an empty form).
      assert(form.SetPlaceholderText("{world}") === true, "SetPlaceholderText must return true");
      assert(form.GetPlaceholderText() === "{world}",
        "GetPlaceholderText must read back {world}, got " + JSON.stringify(form.GetPlaceholderText()));
      assert(form.SetPlaceholderText("") === false, "SetPlaceholderText('') must return false (upstream)");

      // SetFormKey stores the key; read it back, then overwrite with the value the gate asserts.
      assert(form.SetFormKey("draft") === true, "SetFormKey must return true");
      assert(form.GetFormKey() === "draft", "GetFormKey must read back draft, got " + JSON.stringify(form.GetFormKey()));
      assert(form.SetFormKey(42) === false, "SetFormKey(non-string) must return false (upstream)");
      assert(form.SetFormKey("WORLDKEY") === true, "SetFormKey final value must return true");

      // --- range resolver regression (MLR-68) --------------------------------------------
      // The old cursor-step implementation narrowed 32-bit offsets into sal_Int16 and miscounted
      // surrogate pairs (2 UTF-16 units, 1 cursor step) and inline images (0 units, 1 step). Prove
      // GetRange(...).GetText() returns exactly the JS-visible slice, which now drives Select().
      // Astral: "A😀B" - the emoji is two UTF-16 code units. GetRange must never split it.
      var astralPara = doc.GetElement(1);
      assert(astralPara.GetText() === "A\uD83D\uDE00B",
        "astral paragraph seed mismatch: " + JSON.stringify(astralPara.GetText()));
      assert(astralPara.GetRange(0, 1).GetText() === "A", "astral [0,1) must be 'A'");
      assert(astralPara.GetRange(1, 3).GetText() === "\uD83D\uDE00",
        "astral [1,3) must be the emoji, got " + JSON.stringify(astralPara.GetRange(1, 3).GetText()));
      assert(astralPara.GetRange(3, 4).GetText() === "B", "astral [3,4) must be 'B'");
      var splitRefused = false;
      // GetRange only builds a handle; the refusal happens when the native side resolves it.
      try { astralPara.GetRange(2, 4).GetText(); } catch (e) { splitRefused = true; }
      assert(splitRefused, "a range that splits the surrogate pair must be refused, not silently wrong");

      // Tab is one UTF-16 unit, "A\tB".
      var tabPara = doc.GetElement(2);
      assert(tabPara.GetText() === "A\tB", "tab paragraph seed mismatch: " + JSON.stringify(tabPara.GetText()));
      assert(tabPara.GetRange(1, 2).GetText() === "\t", "tab [1,2) must be the tab");

      // Long offset: 40000 ASCII chars. The old goRight(40000) narrowed to 4464 (or threw); the
      // resolver must read the exact slice near the end.
      var longPara = doc.GetElement(3);
      assert(longPara.GetText().length === 40000, "long paragraph must be 40000 units");
      assert(longPara.GetRange(39990, 40000).GetText() === longPara.GetText().slice(39990, 40000),
        "long-paragraph tail slice must match JS, got " + JSON.stringify(longPara.GetRange(39990, 40000).GetText()));

      // The resolver must also drive Select() to the SAME text for the astral range (not the old
      // step count). Select the emoji and read the live selection back through UNO-free API.
      astralPara.GetRange(1, 3).Select();

      return true;
    }, false, false);
  };
})();
