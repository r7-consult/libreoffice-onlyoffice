// Calc denied-close fixture (slice 48). num2word/fixer build their whole edit into
// Asc.plugin.executeCommand("close", script). With an empty hostPermissions grant the raw
// "command" is refused, but the runtime still sends {type:"close"} once the rejected promise
// settles, so the window must hide. Before slice 47's protocol_adapter.cxx fix the raw
// "command" got no reply at all, the promise never settled, and the panel stayed visible.
//
// The script would write A1 if it ever ran; on a correct host A1 stays empty and no Undo action
// is created. An empty grant cannot LogTest, so the host-side `protocol|denied|…|command|…` line
// and the `panel|disposed` line are what tests/test_calc_denied_close.py asserts on.
(function () {
  "use strict";

  Asc.plugin.init = function () {
    Asc.plugin.executeCommand("close", "Api.GetActiveSheet().GetRange('A1').SetValue('SHOULD_NOT_WRITE');");
  };
})();
