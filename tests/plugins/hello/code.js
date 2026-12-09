// Hello fixture, written the way an ONLYOFFICE plugin is written (init(data), callbacks, Asc.scope,
// AddContextMenuItem). Asc.plugin is provided by runtime.js.
// In test mode (info.testMode === true) it runs the checks of stages 4-6 and reports each result
// with executeMethod("LogTest", [name, json]). The harness reads the log.
(function () {
  "use strict";

  function report(name, value) {
    var out = document.getElementById("out");
    if (out) out.textContent += name + ": " + JSON.stringify(value) + "\n";
    Asc.plugin.executeMethod("LogTest", [name, JSON.stringify(value)]);
  }

  Asc.plugin.event_onContextMenuShow = function () {
    Asc.plugin.executeMethod("AddContextMenuItem", [{ items: [{ id: "hello-1", text: "Hello from plugin" }] }]);
  };
  Asc.plugin.attachContextMenuClickEvent("hello-1", function () {
    report("menu_click", "hello-1");
  });

  Asc.plugin.init = function () {
    var info = Asc.plugin.info || {};
    if (!info.testMode) return;

    // Doc-type probe: GetSelectedText succeeds on Writer, throws on Calc (host-documented
    // behavior). Run stage-5 Calc-only checks only when the probe fails.
    function runCalcChecks() {
      // Stage 5a: write 100 x 100 cells in one call; size comes through Asc.scope.
      Asc.scope.size = 100;
      var started = Date.now();
      Asc.plugin.callCommand(function () {
        var n = Asc.scope.size;
        var rows = [];
        for (var r = 0; r < n; r++) {
          var row = [];
          for (var c = 0; c < n; c++) row.push(r * n + c);
          rows.push(row);
        }
        Api.GetActiveSheet().GetRange("A1:CV100").SetValue(rows);
        return "ok";
      }, false, true).then(function (res) {
        report("cmd_fill", { result: res, ms: Date.now() - started });
      }, function (err) {
        report("cmd_fill_error", String(err && err.message));
      });

      // Stage 5b: verify a bulk write before the watchdog interrupts the command.
      Asc.plugin.callCommand(function () {
        var target = Api.GetActiveSheet().GetRange("Z103:AA104");
        var sentinel = [["timeout top left", -102], [-201, "timeout bottom right"]];
        target.SetValue(sentinel);
        if (JSON.stringify(target.GetValue()) !== JSON.stringify(sentinel)) {
          throw new Error("timeout bulk sentinel readback mismatch");
        }
        while (true) {}
      }).then(function () {
        report("cmd_timeout", "unexpected success");
      }, function (err) {
        report("cmd_timeout", String(err && err.message));
      });

      // Stage 5c: read the live Calc selection after the watchdog rolls back the bulk write.
      Asc.plugin.callCommand(function () {
        return Api.GetActiveSheet().GetSelection().GetValue();
      }, false, false).then(function (res) {
        report("cmd_selection", res);
      }, function (err) {
        report("cmd_selection_error", String(err && err.message));
      });

      // The marketplace plugin catches errors. Its first cell must not be left half-written.
      Asc.plugin.callCommand(function () {
        try {
          var i = 0;
          Api.GetActiveSheet().GetRange("Z103:AA103").ForEach(function (cell) {
            if (++i === 2) throw new Error("stop after first write");
            cell.Clear();
            cell.SetNumberFormat("yyyy-mm-dd");
            cell.SetValue(46358);
          });
        } catch (e) { return false; }
      }, false, false).then(function () {
        report("cmd_rollback", "unexpected success");
      }, function (err) {
        report("cmd_rollback", String(err && err.message));
      });
    }

    // Stage 4: method round trip (Writer selection), ONLYOFFICE callback style.
    Asc.plugin.executeMethod("GetSelectedText", [], function (text) {
      if (text === undefined) {
        // Calc: the probe threw, so run the stage-5 Calc checks.
        report("doc_type", "calc");
        runCalcChecks();
      } else {
        // Writer: stage-4 round trip succeeded; skip the Calc-only fill/timeout blocks.
        report("doc_type", "writer");
        report("gst", text);
      }
    });
  };
})();
