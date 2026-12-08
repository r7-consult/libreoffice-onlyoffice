// ApiParagraph.Delete() fixture. Hooks-off build: there is no LogTest reply, so every assertion runs
// INSIDE the single command and throws on mismatch.
//
// Seed (created by the gate): paragraphs "ALPHA", "BRAVO", "CHARLIE" with the caret inside "ALPHA".
// The command deletes a MIDDLE paragraph, which is the case that proves the index is re-resolved: after
// removing "BRAVO", index 1 is "CHARLIE". A second Delete(1) must therefore remove "CHARLIE" and leave
// "ALPHA" alone; a stale range would silently delete a different paragraph. With one paragraph left,
// Delete() must answer false and edit nothing.
//
// The single observable edit is the marker "PASSED" appended to what remains, so the Python gate can
// assert the paragraph list, the body string, exactly one Undo action, and that one Undo restores the
// deleted paragraphs.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.callCommand(function () {
      function assert(ok, message) {
        if (!ok) throw new Error("delete assert: " + message);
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
      assert(doc.GetElementsCount() === 3, "seed must be 3 paragraphs, got " + doc.GetElementsCount());
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "BRAVO", "CHARLIE"]),
        "unexpected seed paragraphs: " + JSON.stringify(texts(doc)));

      // 1. Delete the middle paragraph. Its mark goes with it, so "BRAVO" does not leave an empty
      //    paragraph behind.
      var middle = doc.GetElement(1);
      assert(middle.Delete() === true, "Delete() of a middle paragraph must return true");
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "CHARLIE"]),
        "after deleting BRAVO the paragraphs are " + JSON.stringify(texts(doc)));

      // 2. Delete by index again: index 1 is now CHARLIE, so this proves the index is re-resolved
      //    against the live paragraph list rather than a stale range.
      assert(doc.GetElement(1).Delete() === true, "the second Delete() must return true");
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA"]),
        "after deleting CHARLIE the paragraphs are " + JSON.stringify(texts(doc)));

      // 3. The only paragraph cannot be deleted: Writer ignores it, so Delete() must report false and
      //    leave the text exactly as it was.
      var only = doc.GetElement(0);
      assert(only.Delete() === false, "Delete() of the only paragraph must return false");
      assert(only.GetText() === "ALPHA",
        "a refused Delete() edited the paragraph: " + JSON.stringify(only.GetText()));
      assert(doc.GetElementsCount() === 1, "the only paragraph must survive, got "
        + doc.GetElementsCount());

      // 4. The single deliberate edit the gate observes.
      only.AddText("PASSED");
      assert(only.GetText() === "ALPHAPASSED",
        "marker did not land: " + JSON.stringify(only.GetText()));
      return true;
    }, false, false);
  };
})();
