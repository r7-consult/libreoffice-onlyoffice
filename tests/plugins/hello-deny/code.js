// Deny fixture (config.json declares "hostPermissions": []): every gated call is
// refused at the protocol gate (ProtocolAdapter::onPageMessage). LogTest is itself
// an executeMethod and would be denied too, so this page cannot report results to
// the log; it only fires the gated calls on init so the host writes
// `protocol|denied` lines, which tests/test_stage12.py asserts on.
//
// The raw "command" path (a Document Builder script such as num2word/fixer send)
// must ALSO get a PermissionDenied reply, otherwise its promise never settles and a
// deferred executeCommand("close", script) never closes the panel. This fixture
// fires that path on init so tests/test_stage12.py asserts a `protocol|denied`
// line with type "command" (a host-side observation that needs no document grant).
(function () {
  "use strict";

  Asc.plugin.init = function () {
    // executeMethod needs document.read: denied; the ONLYOFFICE-style callback
    // receives undefined (runtime.js maps the error path to callback(undefined)).
    Asc.plugin.executeMethod("GetSelectedText", [], function () {});

    // callCommand needs document.edit: denied; the returned promise rejects and
    // the rejection is handled here so it never becomes unhandled.
    Asc.plugin.callCommand(function () { return 1; }, false, true).then(
      function () {},
      function () {}
    );

    // Raw "command" needs document.edit: denied. Before the fix this promise hung
    // forever (no reply); now it rejects and settles.
    Asc.plugin.executeCommand("command", "Api.GetActiveSheet().GetRange('A1').SetValue(1);").then(
      function () {},
      function () {}
    );
  };
})();
