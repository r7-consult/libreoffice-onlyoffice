"""Stage 12 gate (draft): the hostPermissions deny path is enforced live.

Fixture: tests/plugins/hello-deny declares "hostPermissions": [] (present but
empty), so every gated message type is refused (src/protocol_adapter.cxx:86-97).

Pass:
  - the hello-deny plugin attaches and handshakes (`protocol|handshake|hello-deny`);
  - at least one `protocol|denied|hello-deny|` line is logged, i.e. the C++ gate
    fired for a gated message type;
  - the attached session is hello-deny (`webhost|created|hello-deny|`) and the
    plain hello plugin never attached (no `webhost|created|hello|` line after
    the mark).

Design note: the page-side probes cannot report their outcome through LogTest,
because LogTest is itself an executeMethod and needs document.read — with an
empty declared list every executeMethod/callCommand is refused before it reaches
the document bridge. The observable contract is therefore host-side only: the
`protocol|denied` log lines. tests/plugins/hello-deny/code.js still calls
executeMethod("GetSelectedText") and callCommand on init so the gate has
something to refuse; the PermissionDenied replies are only observable inside
the page and are deliberately not asserted here.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def run():
    # PLUGINHOST_PLUGIN is read by the panel inside soffice (choosePlugin in
    # src/plugin_panel.cxx); the runner script passes this process's environment
    # through to soffice, so it must be set BEFORE harness.Office().start().
    os.environ["PLUGINHOST_PLUGIN"] = "hello-deny"
    mark = harness.log_mark()
    office = harness.Office().start()
    results = {}
    doc = None
    try:
        doc = office.new_document("calc")
        frame = doc.getCurrentController().getFrame()
        frame.activate()  # stage 8 showed frames must be activated before deck activation
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        created = harness.wait_for_new_log(
            mark, lambda l: "|webhost|created|hello-deny|" in l, timeout=30)
        if not created:
            raise RuntimeError("no webhost|created|hello-deny| log line")

        handshake = harness.wait_for_new_log(
            mark, lambda l: "|protocol|handshake|hello-deny|" in l, timeout=30)
        denied = harness.wait_for_new_log(
            mark, lambda l: "|protocol|denied|hello-deny|" in l, timeout=30)

        lines = harness.read_log_lines()[mark:]
        results["createdLine"] = created[-1]
        results["handshake"] = bool(handshake)
        results["deniedLines"] = denied
        results["noPlainHelloSession"] = not any("|webhost|created|hello|" in l for l in lines)
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()

    print(json.dumps(results, indent=2))
    return (bool(results.get("handshake"))
            and bool(results.get("deniedLines"))
            and bool(results.get("noPlainHelloSession")))


if __name__ == "__main__":
    result = run()
    print("stage12:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
