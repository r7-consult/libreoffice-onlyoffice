// Retained paragraph handles across a callCommand boundary with a HOST Undo between them (slice 58).
//
// Seed (created by the gate): body paragraphs "ALPHA", "BRAVO", "CHARLIE".
//
// Command A deletes paragraph 0 ("ALPHA") and THEN captures a handle to paragraph 1, which is "CHARLIE"
// at that moment. After A commits, the page issues executeMethod("Undo"), which restores ALPHA, so
// paragraph 1 is "BRAVO" again. Command B reuses A's retained handle. Without a command-boundary guard
// the cached QuickJS realm keeps the handle valid (its epoch never moved across commands) and Delete()
// silently removes "BRAVO" -- a paragraph the plugin never saw at that ordinal in this command.
//
// With the guard, command B refuses the handle (Delete() false, AddText/range Select throw "stale",
// zero edits) and a freshly acquired handle still writes the intended paragraph. The single observable
// edit is the marker "PASSED" on "BRAVO".
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // Command A: move the paragraphs, then capture a handle at the NEW ordinal 1 ("CHARLIE").
    Asc.plugin.callCommand(function () {
      function texts(doc) {
        var out = [];
        var count = doc.GetElementsCount();
        for (var i = 0; i < count; i++) { out.push(doc.GetElement(i).GetText()); }
        return out;
      }
      function assert(ok, message) { if (!ok) throw new Error("command-handles assert: " + message); }
      var doc = Api.GetDocument();
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "BRAVO", "CHARLIE"]),
        "unexpected seed: " + JSON.stringify(texts(doc)));
      assert(doc.GetElement(0).Delete() === true, "deleting ALPHA must succeed");
      assert(JSON.stringify(texts(doc)) === JSON.stringify(["BRAVO", "CHARLIE"]),
        "after deleting ALPHA: " + JSON.stringify(texts(doc)));
      // Captured AFTER the delete, so this handle is valid under command A's final epoch.
      globalThis.captured = doc.GetElement(1); // "CHARLIE"
      globalThis.capturedRange = globalThis.captured.GetRange(0, 2);
      assert(globalThis.captured.GetText() === "CHARLIE", "captured must be CHARLIE");
      return true;
    }, false, false).then(function () {
      // HOST Undo restores ALPHA; paragraph 1 is now "BRAVO", not the "CHARLIE" the handle was built on.
      Asc.plugin.executeMethod("Undo", [], function () {
        // Command B: a new command. The host rotates the Writer handle epoch before this body runs.
        Asc.plugin.callCommand(function () {
          function texts(doc) {
            var out = [];
            var count = doc.GetElementsCount();
            for (var i = 0; i < count; i++) { out.push(doc.GetElement(i).GetText()); }
            return out;
          }
          function assert(ok, message) { if (!ok) throw new Error("command-handles assert: " + message); }
          var doc = Api.GetDocument();
          assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "BRAVO", "CHARLIE"]),
            "Undo must restore the seed before command B: " + JSON.stringify(texts(doc)));
          assert(globalThis.captured !== undefined, "the saved handle must survive into the next command");
          // The saved handle's ordinal now names BRAVO, never having been part of command B.
          assert(globalThis.captured.Delete() === false,
            "a handle from an earlier command must answer false, not delete the paragraph now at its ordinal");
          var addRefused = false;
          try { globalThis.captured.AddText("WRONG"); } catch (e) { addRefused = /stale/.test(String(e)); }
          assert(addRefused, "a handle from an earlier command must refuse AddText as stale");
          var selectRefused = false;
          try { globalThis.capturedRange.Select(); } catch (e) { selectRefused = /stale/.test(String(e)); }
          assert(selectRefused, "a range from an earlier command must refuse Select as stale");
          assert(JSON.stringify(texts(doc)) === JSON.stringify(["ALPHA", "BRAVO", "CHARLIE"]),
            "a stale handle must not edit any paragraph: " + JSON.stringify(texts(doc)));
          // A handle acquired in THIS command is valid and writes the paragraph the plugin asked for.
          var fresh = doc.GetElement(1);
          assert(fresh.GetText() === "BRAVO", "fresh index 1 must be BRAVO, got " + JSON.stringify(fresh.GetText()));
          fresh.AddText("PASSED");
          assert(fresh.GetText() === "BRAVOPASSED", "marker did not land: " + JSON.stringify(fresh.GetText()));
          return true;
        }, false, false);
      });
    });
  };
})();
