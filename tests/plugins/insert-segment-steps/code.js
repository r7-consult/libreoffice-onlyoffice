// Pass-2 cursor-step fixture (slice 62).
//
// insertSegmentsAt formatted pass 2 by walking back over the inserted text's UTF-16 length. A
// cursor position is a Unicode SCALAR, so a supplementary character (surrogate pair) is TWO code
// units but ONE position. The walk-back therefore overshot by one position per surrogate pair.
//
// The overshoot is only OBSERVABLE when the block begins the document body: the walk-back is
// measured from the block's end to the block's start, and with no preceding paragraph the extra
// position has nowhere to land. Writer then reports the walk as FAILED (goLeft returns false), the
// cursor does not move, and the per-run selections slide by one position: the bold run's selection
// grows past its own text and swallows the following tab. (For a block later in the body the
// overshoot lands on the previous paragraph's mark and the block's own weights stay correct, so the
// defect is invisible there.)
//
// This fixture therefore inserts the block at the START of an empty document via InsertContent at
// the caret, so the block is the FIRST paragraph. The block is [run "A😀B" bold][tab][run "C"
// italic]; pre-fix the tab was bolded and the italic run lost its italic. Post-fix the tab is plain
// and "C" is italic. The Python gate asserts the exact per-character weight and posture via UNO.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("insert-segment-steps assert: " + message);
      }
      var doc = Api.GetDocument();
      var EMOJI = "\uD83D\uDE00"; // U+1F600: one cursor position, two UTF-16 units

      // Empty document: one empty paragraph, caret at its start. InsertContent writes there, so the
      // block becomes the document's first paragraph and pass 2 walks back from the body start.
      assert(doc.GetElementsCount() === 1, "the empty document must have one empty paragraph, got "
        + doc.GetElementsCount());
      assert(doc.GetElement(0).GetText() === "", "the first paragraph must be empty, got "
        + JSON.stringify(doc.GetElement(0).GetText()));

      // The block: bold "A😀B", a tab, italic "C". partsToSegments => [{text,props},{tab},{text,props}]
      // and one insertSegmentsAt pass over the three segments.
      var p = Api.CreateParagraph();
      var r1 = Api.CreateRun();
      r1.AddText("A" + EMOJI + "B");
      r1.SetBold(true);
      var r2 = Api.CreateRun();
      r2.AddTabStop();                 // trailing-control slot -> one {tab} segment
      var r3 = Api.CreateRun();
      r3.AddText("C");
      r3.SetItalic(true);
      p.AddElement(r1);
      p.AddElement(r2);
      p.AddElement(r3);
      doc.InsertContent([p], false);
      var got = doc.GetElement(0).GetText();
      assert(got === "A" + EMOJI + "B\tC", "inserted text is " + JSON.stringify(got));

      // A second, plain paragraph proves the block landed in the first paragraph and the document is
      // still usable; it also gives pass 2 a following sibling it must not spill onto.
      var marker = Api.CreateParagraph();
      var m = Api.CreateRun();
      m.AddText("PASSED");
      marker.AddElement(m);
      assert(doc.Push(marker) === true, "Push(marker) returns true");
      assert(doc.GetElement(1).GetText() === "PASSED", "marker text is "
        + JSON.stringify(doc.GetElement(1).GetText()));
      return true;
    }, false, false);
  };
})();
