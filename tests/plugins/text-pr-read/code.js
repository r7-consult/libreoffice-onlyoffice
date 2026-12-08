// Live character-property READ fixture. Hooks-off build: there is no LogTest reply, so every read
// assertion runs INSIDE the command and throws on mismatch; only after all of them pass does the
// fixture append the distinguishable marker "PASSED". The Python gate asserts that marker through
// UNO, so a missing marker means an assertion threw (host.log carries "command|error").
//
// Seed (created by the gate): paragraph 0 = plain "AB" + bold/20pt "CD".
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("read assert: " + message);
      }
      var doc = Api.GetDocument();
      var paragraph = doc.GetElement(0);
      assert(paragraph.GetClassType() === "paragraph", "GetClassType");

      // Children: Writer portions of this paragraph. GetElement is index-based and returns null out
      // of range (upstream word/apiBuilder.js:11337).
      var count = paragraph.GetElementsCount();
      assert(count === 2, "two run-like portions, got " + count);
      assert(paragraph.GetElement(2) === null, "out of range -> null");
      assert(paragraph.GetElement(-1) === null, "negative index -> null");
      var plain = paragraph.GetElement(0);
      var bold = paragraph.GetElement(1);
      assert(plain.GetText() === "AB", "child 0 text, got " + JSON.stringify(plain.GetText()));
      assert(bold.GetText() === "CD", "child 1 text, got " + JSON.stringify(bold.GetText()));

      // Detached defaults must not leak into live reads.
      var plainPr = plain.GetTextPr();
      assert(plainPr.GetBold() === false, "AB must not be bold");
      assert(plainPr.GetItalic() === false, "AB must not be italic");
      assert(Math.abs(plainPr.GetFontSize() - 12.0) < 0.01,
        "AB font size, got " + plainPr.GetFontSize());
      assert(plainPr.GetUnderline() === false, "AB must not be underlined");
      assert(typeof plainPr.GetFontFamily() === "string" && plainPr.GetFontFamily() !== "",
        "AB font family, got " + JSON.stringify(plainPr.GetFontFamily()));

      var boldPr = bold.GetTextPr();
      assert(boldPr.GetBold() === true, "CD must be bold");
      assert(Math.abs(boldPr.GetFontSize() - 20.0) < 0.01,
        "CD font size, got " + boldPr.GetFontSize());
      assert(boldPr.GetUnderline() === false, "CD must not be underlined");
      assert(boldPr.GetFontFamily() === plainPr.GetFontFamily(), "same family as AB");

      // Paragraph mark (upstream ApiParagraph.GetTextPr reads Paragraph.TextPr.Value). Measured on
      // 25.8: applying bold/20pt through the last portion also sets the mark, and the mark is what
      // the paragraph end reports.
      var markPr = paragraph.GetTextPr();
      assert(markPr.GetBold() === true, "paragraph mark must be bold");
      assert(Math.abs(markPr.GetFontSize() - 20.0) < 0.01,
        "paragraph mark font size, got " + markPr.GetFontSize());

      // Mixed selection: the gate selects the whole paragraph, so bold/size differ between its
      // portions and must read null (upstream reports such a property as undefined), not false.
      var mixedPr = doc.GetRangeBySelect().GetTextPr();
      assert(mixedPr.GetBold() === null, "mixed bold -> null, got " + mixedPr.GetBold());
      assert(mixedPr.GetFontSize() === null, "mixed size -> null, got " + mixedPr.GetFontSize());
      assert(typeof mixedPr.GetFontFamily() === "string" && mixedPr.GetFontFamily() !== "",
        "a property with one value across the selection must stay concrete");

      // One deliberate edit: the only reason the document is allowed to change in this gate.
      doc.GetElement(0).AddText("PASSED");
      return true;
    }, false, false);
  };
})();
