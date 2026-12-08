// Context-menu fixture: proves AddContextMenuItem/UpdateContextMenuItem reach the native interceptor
// cache and that a native click dispatch comes back to the plugin's page callback.
//
// The gate drives the real UNO entry point (`vnd.pluginhost:<pluginId>:<itemId>` through the
// frame's ProtocolHandler, see src/menu_dispatch.cxx), so nothing about the click is faked: the
// page registers items, the host stores them, the host dispatches, the page handler writes a cell.
// Hooks-off: no LogTest, the proof is the document.
(function () {
  "use strict";

  function record(cell, value) {
    // callCommand serialises only the function source, so closed-over locals are not visible
    // inside the command. Pass them the ONLYOFFICE way: plain data on Asc.scope.
    Asc.scope.cell = cell;
    Asc.scope.value = value;
    Asc.plugin.callCommand(function () {
      Api.GetActiveSheet().GetRange(Asc.scope.cell).SetValue(Asc.scope.value);
      return "ok";
    }, false, false);
  }

  Asc.plugin.attachContextMenuClickEvent("live-add", function (data) {
    record("A1", "add:" + (data && data.id));
  });

  Asc.plugin.attachContextMenuClickEvent("live-update", function (data) {
    record("B1", "update:" + (data && data.id));
  });

  Asc.plugin.init = function () {
    // AddContextMenuItem: the first registration; UpdateContextMenuItem replaces it afterwards.
    Asc.plugin.executeMethod("AddContextMenuItem", [{
      items: [{ id: "live-add", text: "Live add" }]
    }], function () {
      Asc.plugin.executeMethod("UpdateContextMenuItem", [{
        items: [{ id: "live-update", text: "Live update" }]
      }], function () {});
    });
  };
})();
