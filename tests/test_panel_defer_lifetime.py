#!/usr/bin/env python3
"""Linux live gate: use the prebuilt Office Python, fresh harness profile + OXT,
PLUGINHOST_LOG, PLUGINHOST_PLUGINS_DIR=tests/plugins and PLUGINHOST_PLUGIN=hello.
Run on an isolated X11 display. No document, Frame, broadcaster or test hooks.
"""
import os
from pathlib import Path
import tempfile
import threading

URL = "private:resource/toolpanel/org.example.pluginhost/"
SESSION = "hello|untitled"
DOOMED = ("panel|created|" + URL + "Doomed", "panel|disposed|" + URL + "Doomed")
HANDSHAKE = "protocol|handshake|" + SESSION
HIDDEN = "webhost|hidden|" + SESSION
FULL_LIFECYCLE = DOOMED + (
    "panel|created|" + URL + "Survivor",
    "webhost|created|" + SESSION + "|count=1",
    HANDSHAKE,
    "panel|disposed|" + URL + "Survivor",
    HIDDEN,
)

# Install this small in-process probe only in the throwaway profile. Two remote
# calls (create then dispose) would race the already-posted VCL callback.
PROBE = """\
import traceback
import unohelper
from com.sun.star.awt import XCallback
from com.sun.star.beans import PropertyValue
from com.sun.star.beans.PropertyState import DIRECT_VALUE

def schedule(parent, url, done):
    ctx = XSCRIPTCONTEXT.getComponentContext()
    factory = ctx.ServiceManager.createInstanceWithContext("org.example.pluginhost.PanelFactory", ctx)
    queue = ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx)

    class DisposeInOneTurn(unohelper.Base, XCallback):
        def notify(self, unused):
            try:
                panel = factory.createUIElement(url, (PropertyValue("ParentWindow", 0, parent, DIRECT_VALUE),))
                panel.dispose()
                del panel  # release before returning to VCL
                queue.addCallback(done, "drained")  # FIFO fence behind the panel's attach callback
            except Exception:
                done.notify(traceback.format_exc())

    queue.addCallback(DisposeInOneTurn(), None)
"""


def check_lifecycle(lines, expected):
    events = (line.partition("|")[2] for line in lines)
    relevant = ("panel|created|", "panel|disposed|", "webhost|created|",
                "webhost|reattached|", "protocol|handshake|", "webhost|hidden|")
    actual = tuple(s for s in events if s.startswith(relevant))
    assert actual == expected, (actual, expected)


def run():
    import harness
    import unohelper
    from com.sun.star.awt import XCallback, Rectangle, WindowDescriptor
    from com.sun.star.awt.WindowClass import TOP
    from com.sun.star.beans import PropertyValue
    from com.sun.star.beans.PropertyState import DIRECT_VALUE

    class Fence(unohelper.Base, XCallback):
        def __init__(self):
            self.event = threading.Event()
            self.result = None

        def notify(self, value):
            self.result = value
            self.event.set()

    assert os.environ["PLUGINHOST_PLUGIN"] == "hello" and os.environ["PLUGINHOST_LOG"]
    scripts = Path(os.environ["PLUGINHOST_PROFILE_DIR"]) / "user/Scripts/python"
    scripts.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", prefix="panel_probe_", suffix=".py", dir=scripts) as macro:
        macro.write(PROBE)
        macro.flush()
        with harness.checked_office() as office:
            ctx = office.ctx
            toolkit = ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.Toolkit", ctx)
            parent = toolkit.createWindow(WindowDescriptor(TOP, "window", None, -1, Rectangle(0, 0, 400, 300), 0))
            try:
                provider = ctx.getValueByName("/singletons/com.sun.star.script.provider.theMasterScriptProviderFactory")
                script = provider.createScriptProvider("").getScript(
                    f"vnd.sun.star.script:{Path(macro.name).name}$schedule?language=Python&location=user")
                mark = harness.log_mark()
                done = Fence()
                script.invoke((parent, URL + "Doomed", done), (), ())
                assert done.event.wait(20), "in-process disposal fence not reached"
                assert done.result == "drained", done.result
                check_lifecycle(harness.read_log_lines()[mark:], DOOMED)

                survivor_mark = harness.log_mark()
                factory = ctx.ServiceManager.createInstanceWithContext("org.example.pluginhost.PanelFactory", ctx)
                panel = factory.createUIElement(URL + "Survivor", (PropertyValue("ParentWindow", 0, parent, DIRECT_VALUE),))
                try:
                    assert harness.wait_for_new_log(survivor_mark, lambda s: s.endswith("|" + HANDSHAKE)), (
                        "survivor page did not handshake", harness.read_log_lines()[survivor_mark:])
                finally:
                    panel.dispose()
                assert harness.wait_for_new_log(survivor_mark, lambda s: s.endswith("|" + HIDDEN)), (
                    "survivor browser not hidden", harness.read_log_lines()[survivor_mark:])
            finally:
                parent.dispose()
    # Include events between the two panels and during parent/Office shutdown.
    check_lifecycle(harness.read_log_lines()[mark:], FULL_LIFECYCLE)
    print("PASS frameless disposed panel: no browser; survivor: one browser, handshake, hidden; clean exit")


if __name__ == "__main__":
    run()
