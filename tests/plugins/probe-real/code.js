// Phase 5 interaction-path probe: call the executeMethod names used by real ONLYOFFICE plugins
// (context_menu_example, example_search_replace) and report each result through LogTest.
(function () {
  "use strict";

  function report(name, value) {
    var out = document.getElementById("out");
    if (out) out.textContent += name + ": " + JSON.stringify(value) + "\n";
    Asc.plugin.executeMethod("LogTest", [name, JSON.stringify(value)]);
  }

  var steps = [
    ["current_word", "GetCurrentWord", []],
    ["replace_word", "ReplaceCurrentWord", ["probed"]],
    ["update_menu", "UpdateContextMenuItem", [{ items: [{ id: "probe-1", text: "Probe" }] }]],
    ["add_menu", "AddContextMenuItem", [{ items: [{ id: "probe-2", text: "Probe add" }] }]]
  ];

  Asc.plugin.init = function () {
    if (!(Asc.plugin.info || {}).testMode) return;
    var i = 0;
    function next() {
      if (i >= steps.length) return;
      var step = steps[i++];
      Asc.plugin.executeMethod(step[1], step[2], function (result) {
        report(step[0], result === undefined ? "undefined" : result);
        next();
      });
    }
    next();
    // GetImageDataFromSelection needs an image to be inserted and selected by the harness
    // while this page is live, so poll instead of calling once.
    var tries = 0;
    (function pollImage() {
      tries++;
      Asc.plugin.executeMethod("GetImageDataFromSelection", [], function (result) {
        // The bridge answer is already the {src, width, height} object ONLYOFFICE returns; the
        // executeMethod callback hands back the parsed value, so report it unchanged for the gate.
        if (result && typeof result === "object" && typeof result.src === "string") {
          report("image_data", { src: result.src, width: result.width, height: result.height });
        } else if (tries < 40) {
          setTimeout(pollImage, 500);
        } else {
          report("image_data", "no-image-in-timeout");
        }
      });
    })();
  };
})();
