// ApiDocument.Push(detached paragraph) fixture. Hooks-off build: there is no LogTest reply, so every
// assertion runs INSIDE the single command and throws on mismatch.
//
// Seed (created by the gate): one Writer paragraph "ALPHA" with the caret in it.
// The command builds a detached paragraph in the shape cvbuilder uses -- a bold run "BRAVO", plain
// text "CHARLIE", and paragraph properties SetJc("center")/SetSpacingAfter(240) applied BEFORE the
// Push -- then pushes it. It also proves the refusals that must never reach the document: a repeat
// Push of the same paragraph answers false, an empty detached paragraph still appends one paragraph,
// and every wrong receiver (a live paragraph, a run handle, a bare object) throws TypeError.
//
// The single deliberate edit the gate observes is the marker "PASSED" appended to the pushed
// paragraph, so the Python gate can assert the paragraph list, body string, the bold/plain split of
// the pushed runs, the paragraph formatting, exactly one Undo action, and that one Undo restores the
// seed.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("push assert: " + message);
      }
      function texts(doc) {
        var out = [];
        var count = doc.GetElementsCount();
        for (var i = 0; i < count; i++) {
          out.push(doc.GetElement(i).GetText());
        }
        return out;
      }
      var doc = Api.GetDocument();
      assert(doc.GetElementsCount() === 1, "seed must be 1 paragraph, got " + doc.GetElementsCount());
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA"]),
        "unexpected seed paragraphs: " + JSON.stringify(texts(doc)));

      // 1. A detached paragraph carrying a bold run and plain text, with paragraph formatting set
      //    BEFORE the Push (the cvbuilder shape). Push must append it and return true.
      var pushed = Api.CreateParagraph();
      pushed.AddElement(Api.CreateRun().SetBold(true).AddText("BRAVO"));
      pushed.AddText("CHARLIE");
      pushed.SetJc("center");
      pushed.SetSpacingAfter(240);
      assert(pushed.GetText() === "BRAVOCHARLIE",
        "detached paragraph text is " + JSON.stringify(pushed.GetText()));
      assert(doc.Push(pushed) === true, "Push() of a detached paragraph must return true");
      assert(doc.GetElementsCount() === 2,
        "the body must grow by one paragraph, got " + doc.GetElementsCount());
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "BRAVOCHARLIE"]),
        "after Push the paragraphs are " + JSON.stringify(texts(doc)));

      // 2. The pushed paragraph carries its paragraph properties, read back through the live mark.
      var live = doc.GetElement(1);
      var pr = live.GetParaPr();
      assert(pr.GetJc() === "center", "pushed jc is " + JSON.stringify(pr.GetJc()));
      assert(pr.GetSpacingAfter() === 240, "pushed spacingAfter is " + JSON.stringify(pr.GetSpacingAfter()));

      // 3. Repeat Push of the SAME paragraph is upstream's IsUseInDocument() -> false, no edit.
      assert(doc.Push(pushed) === false, "a repeat Push must return false");
      assert(doc.GetElementsCount() === 2,
        "a repeat Push edited the body, got " + doc.GetElementsCount());

      // 4. An empty detached paragraph still appends one (empty) paragraph.
      assert(doc.Push(Api.CreateParagraph()) === true, "Push() of an empty paragraph must return true");
      assert(doc.GetElementsCount() === 3,
        "an empty Push must still append a paragraph, got " + doc.GetElementsCount());
      assert(doc.GetElement(2).GetText() === "",
        "the appended empty paragraph has text " + JSON.stringify(doc.GetElement(2).GetText()));

      // 5. Every wrong receiver throws TypeError and must not reach the document. A live paragraph
      //    has no detached parts, so it is refused rather than silently duplicating content.
      var threw = 0;
      [function () { doc.Push(); },
       function () { doc.Push(Api.CreateParagraph(), true); },
       function () { doc.Push(Api.CreateRun()); },
       function () { doc.Push(doc.GetElement(0)); },
       function () { doc.Push({}); }].forEach(function (fn) {
        try {
          fn();
        } catch (e) {
          if (e instanceof TypeError) {
            threw++;
            return;
          }
          throw e;
        }
      });
      assert(threw === 5, "expected 5 TypeError refusals, got " + threw);
      assert(doc.GetElementsCount() === 3,
        "a refused Push edited the body, got " + doc.GetElementsCount());

      // 6. The single deliberate edit the gate observes.
      live.AddText("PASSED");
      assert(live.GetText() === "BRAVOCHARLIEPASSED",
        "marker did not land: " + JSON.stringify(live.GetText()));
      return true;
    }, false, false);
  };
})();
