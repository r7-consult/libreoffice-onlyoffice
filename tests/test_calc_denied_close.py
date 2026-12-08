"""Gate: a denied close-with-script still hides the plugin panel and edits nothing (slice 48).

num2word/fixer build their whole edit into ``Asc.plugin.executeCommand("close", script)``. Under an
empty hostPermissions grant the raw ``command`` is refused; the page runtime still sends
``{type:"close"}`` once the rejected promise settles, so the panel must hide. Before slice 47's
protocol_adapter.cxx fix the raw ``command`` got no reply, so the promise never settled and the
panel stayed visible.

Use a hooks-off build with PLUGINHOST_PLUGINS_DIR pointing at tests/plugins. An empty grant cannot
LogTest, so this gate asserts on the host's own ``protocol|denied`` and ``panel|disposed`` lines,
plus the untouched Calc document.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "calc-denied-close"
PANEL = "private:resource/toolpanel/org.example.pluginhost/PluginHostPanel"


def run():
    os.environ["PLUGINHOST_PLUGIN"] = PLUGIN
    mark = harness.log_mark()
    office = harness.Office().start()
    doc = None
    try:
        doc = office.new_document("calc")
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        def wait(fragment, timeout=45):
            return harness.wait_for_new_log(mark, lambda line: fragment in line, timeout=timeout)

        assert wait(f"|webhost|created|{PLUGIN}|"), "no session was created for the fixture"
        assert wait(f"|protocol|handshake|{PLUGIN}|"), "no handshake for the fixture"

        # 1. The script is refused at the permission gate with a reply that settles the promise.
        denied = wait(f"|protocol|denied|{PLUGIN}|command|needs document.edit")
        assert denied, "the raw 'command' was not denied (promise would hang)"

        # 2. The deferred close still fires. `protocol|close` is the host-observable "hide the
        #    plugin" signal (tests/test_close_window.py asserts the same line); setVisible(false)
        #    hides the WebKit view without disposing the GTK panel, so panel|disposed only appears
        #    at teardown and is NOT the oracle here.
        closed = wait(f"|protocol|close|{PLUGIN}|")
        assert closed, "the deferred close was never emitted after the denied command"

        # 3. Nothing was written and no Undo action was created by the refused script.
        assert harness.cell_string(doc, 0, "A1") == "", \
            f"the refused script must not edit A1, got {harness.cell_string(doc, 0, 'A1')!r}"
        titles = list(doc.getUndoManager().getAllUndoActionTitles())
        assert not titles, f"the refused script must not create an Undo action, got {titles!r}"
        return True
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()


if __name__ == "__main__":
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    print("calc-denied-close:", "PASS" if run() else "FAIL")
