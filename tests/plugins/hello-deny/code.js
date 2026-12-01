// Deny fixture (config.json declares "hostPermissions": []): every gated call is
// refused at the protocol gate (src/protocol_adapter.cxx:86-97). LogTest is itself
// an executeMethod and would be denied too, so this page cannot report results to
// the log; it only fires the two gated calls on init so the host writes
// `protocol|denied` lines, which tests/test_stage12.py asserts on. The
// PermissionDenied error replies stay inside the page and are not asserted.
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
  };
})();
