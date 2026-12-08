// Content-control READ + NAVIGATION fixture (slice 55, MLR-69).
//
// This fixture uses ONLY the legacy dispatch the pinned upstream examples use:
//   Asc.plugin.executeMethod("GetAllContentControls");          // no callback
//   Asc.plugin.onMethodReturn = function (returnValue) { ... Asc.plugin.info.methodName ... }
// There is no explicit callback anywhere, so a host that answers only the callback form fails here.
//
// The chain is document-observable, because the hooks-off build has no LogTest:
//   GetAllContentControls -> the array must list two body controls AND the table-cell control;
//   MoveCursorToContentControl([second, true])  -> then SelectContentControl([first]) selects
//   control 1's WHOLE range -> PasteText("REPLACED") replaces it (control 1 text = REPLACED);
//   GetCurrentContentControl must now resolve to control 1's token (the caret is inside it) ->
//   MoveCursorToContentControl([second, true]) puts the caret at the START of control 2 ->
//   PasteText("SECOND") inserts there, so control 2 reads SECON<orig>. A wrong token mid-chain
//   writes into the wrong control and the gate fails.
(function () {
  "use strict";

  var ids = null;
  var phase = "start";

  Asc.plugin.init = function () {
    Asc.plugin.executeMethod("GetAllContentControls");
  };

  Asc.plugin.onMethodReturn = function (returnValue) {
    var method = (Asc.plugin.info || {}).methodName;
    function assert(ok, message) {
      if (!ok) throw new Error("content-control assert (" + method + "): " + message);
    }

    if (method === "GetAllContentControls") {
      assert(phase === "start", "unexpected first reply");
      assert(Array.isArray(returnValue), "GetAllContentControls must answer an array");
      assert(returnValue.length === 3, "expected 3 controls (2 body + 1 table cell), got " + returnValue.length
        + " " + JSON.stringify(returnValue));
      var tags = returnValue.map(function (item) { return item.Tag; }).sort();
      assert(tags.join(",") === "cell,dup,dup", "tags must be cell,dup,dup, got " + tags.join(","));
      var seen = {};
      for (var i = 0; i < returnValue.length; ++i) {
        var item = returnValue[i];
        assert(typeof item.InternalId === "string" && item.InternalId.length > 0,
          "every record needs a non-empty string InternalId");
        assert(/^[A-Za-z0-9_-]+$/.test(item.InternalId),
          "InternalId must be selector-safe, got " + JSON.stringify(item.InternalId));
        assert(!seen[item.InternalId], "InternalIds must be unique");
        seen[item.InternalId] = true;
      }
      ids = returnValue.map(function (item) { return item.InternalId; });
      phase = "moved-start";
      Asc.plugin.executeMethod("MoveCursorToContentControl", [ids[1], true]);
      return;
    }

    if (method === "MoveCursorToContentControl") {
      if (phase === "moved-start") {
        phase = "selected";
        Asc.plugin.executeMethod("SelectContentControl", [ids[0]]);
        return;
      }
      assert(phase === "moved-end", "unexpected MoveCursorToContentControl phase " + phase);
      phase = "second-paste";
      Asc.plugin.executeMethod("PasteText", ["SECOND"]);
      return;
    }

    if (method === "SelectContentControl") {
      assert(phase === "selected", "unexpected SelectContentControl phase " + phase);
      phase = "first-paste";
      // PasteText replaces the live selection, so this writes into the control the previous call
      // selected - never back at the original caret.
      Asc.plugin.executeMethod("PasteText", ["REPLACED"]);
      return;
    }

    if (method === "PasteText") {
      if (phase === "first-paste") {
        phase = "check-current";
        Asc.plugin.executeMethod("GetCurrentContentControl");
        return;
      }
      assert(phase === "second-paste", "unexpected PasteText phase " + phase);
      phase = "done";
      return;
    }

    if (method === "GetCurrentContentControl") {
      assert(phase === "check-current", "unexpected GetCurrentContentControl phase " + phase);
      assert(returnValue === ids[0],
        "the caret must resolve to the control just pasted into (" + ids[0] + "), got "
        + JSON.stringify(returnValue));
      phase = "moved-end";
      Asc.plugin.executeMethod("MoveCursorToContentControl", [ids[1], true]);
      return;
    }
  };
})();
