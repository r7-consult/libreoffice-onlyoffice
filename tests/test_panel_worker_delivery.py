#!/usr/bin/env python3
"""Linux live gate. Use the same fresh hello profile and X11 setup as test_panel_defer_lifetime.py.

Example: PLUGINHOST_PLUGIN=hello PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins" \
    run_action tests/test_panel_worker_delivery.py   # helper in docs/RESULTS.md

The in-process part substitutes AsyncCallback only while creating each panel.
No preload or product hooks; tests receiver delivery, not VCL's scheduling or SolarMutex ownership.
"""
import ctypes
import os
from pathlib import Path
import tempfile
import threading
import traceback

BASE = "private:resource/toolpanel/org.example.pluginhost/"


def schedule(done):
    import unohelper
    from com.sun.star.awt import XRequestCallback, XCallback, WindowDescriptor, Rectangle
    from com.sun.star.awt.WindowClass import TOP
    from com.sun.star.beans import PropertyValue
    from com.sun.star.beans.PropertyState import DIRECT_VALUE
    from com.sun.star.lang import XMultiComponentFactory
    from com.sun.star.uno import XComponentContext

    ctx = XSCRIPTCONTEXT.getComponentContext()
    manager = ctx.ServiceManager
    glib = ctypes.CDLL("libglib-2.0.so.0")
    ptr, uint = ctypes.c_void_p, ctypes.c_uint
    for name, result, args in (
        ("g_main_current_source", ptr, []), ("g_source_get_id", uint, [ptr]),
        ("g_main_context_find_source_by_id", ptr, [ptr, uint]),
        ("g_idle_source_new", ptr, []), ("g_source_attach", uint, [ptr, ptr]),
        ("g_source_destroy", None, [ptr]), ("g_source_unref", None, [ptr]),
    ):
        fn = getattr(glib, name)
        fn.restype, fn.argtypes = result, args

    def marker():
        src = glib.g_idle_source_new()
        try:
            return glib.g_source_attach(src, None)
        finally:
            glib.g_source_destroy(src)
            glib.g_source_unref(src)

    class Services(unohelper.Base, XComponentContext, XMultiComponentFactory, XRequestCallback):
        receiver = None
        expected = 0
        intercept = False

        def getServiceManager(self):
            return self

        def getValueByName(self, name):
            return ctx.getValueByName(name)

        def createInstanceWithContext(self, name, unused):
            if self.intercept and name == "com.sun.star.awt.AsyncCallback":
                return self
            if name == "com.sun.star.awt.Toolkit" and self.expected:
                # The hidden-peer request must come from the very source armed by the worker.
                src = glib.g_main_current_source()
                assert src and glib.g_source_get_id(src) == self.expected
                assert threading.get_native_id() == os.getpid()
                print(f"hidden-peer request: UI tid={os.getpid()} source={self.expected}", flush=True)
                done.notify("UI source matched")
                self.expected = 0
            return manager.createInstanceWithContext(name, ctx)

        def createInstanceWithArgumentsAndContext(self, name, args, unused):
            return manager.createInstanceWithArgumentsAndContext(name, args, ctx)

        def getAvailableServiceNames(self):
            return manager.getAvailableServiceNames()

        def addCallback(self, receiver, unused):
            assert self.receiver is None
            self.receiver = receiver

    class Trial(unohelper.Base, XCallback):
        def notify(self, unused):
            try:
                assert threading.get_native_id() == os.getpid()
                services = Services()
                factory = manager.createInstanceWithContext("org.example.pluginhost.PanelFactory", services)
                toolkit = manager.createInstanceWithContext("com.sun.star.awt.Toolkit", ctx)
                parent = toolkit.createWindow(WindowDescriptor(TOP, "window", None, -1, Rectangle(0, 0, 400, 300), 0))
                args = (PropertyValue("ParentWindow", 0, parent, DIRECT_VALUE),)
                for case in ("Doomed", "Survivor"):
                    services.intercept = True
                    panel = factory.createUIElement(BASE + case, args)
                    services.intercept = False
                    receiver, services.receiver = services.receiver, None
                    assert receiver is not None, "panel did not enqueue receiver"
                    completed = []

                    def deliver():
                        tid = threading.get_native_id()
                        assert tid != os.getpid()
                        receiver.notify(None)
                        completed.append(tid)

                    before = marker()
                    worker = threading.Thread(target=deliver)
                    worker.start()
                    worker.join(8)
                    assert completed, "worker did not return from panel receiver"
                    after = marker()
                    # Fail closed on unrelated allocations; never guess an ID from a range.
                    assert after == before + 2, ("expected exactly one attached source", before, after)
                    source = before + 1
                    assert glib.g_main_context_find_source_by_id(None, source)
                    print(f"{case} worker tid={completed[0]} armed source={source}", flush=True)
                    if case == "Doomed":
                        panel.dispose()
                        assert not glib.g_main_context_find_source_by_id(None, source), "source survived dispose"
                        print(f"Doomed source={source} absent after dispose", flush=True)
                    else:
                        services.expected = source
                done.notify((parent, panel))
            except Exception:
                done.notify(traceback.format_exc())

    manager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx).addCallback(Trial(), None)


def run():
    import harness
    import unohelper
    from com.sun.star.awt import XCallback
    from test_panel_defer_lifetime import check_lifecycle, FULL_LIFECYCLE, HANDSHAKE

    class Result(unohelper.Base, XCallback):
        def notify(self, value):
            if value == "UI source matched":
                peer.set()
                return
            self.value = value
            event.set()

    assert os.environ["PLUGINHOST_PLUGIN"] == "hello" and os.environ["PLUGINHOST_LOG"]
    scripts = Path(os.environ["PLUGINHOST_PROFILE_DIR"]) / "user/Scripts/python"
    scripts.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=scripts, prefix="worker_probe_", suffix=".py") as macro:
        macro.write(Path(__file__).read_bytes())
        macro.flush()
        with harness.checked_office() as office:
            mark = harness.log_mark()
            provider = office.ctx.getValueByName("/singletons/com.sun.star.script.provider.theMasterScriptProviderFactory")
            script = provider.createScriptProvider("").getScript(
                f"vnd.sun.star.script:{Path(macro.name).name}$schedule?language=Python&location=user")
            event, peer, result = threading.Event(), threading.Event(), Result()
            script.invoke((result,), (), ())
            assert event.wait(25), "UI trial timed out"
            assert not isinstance(result.value, str), result.value
            parent, panel = result.value
            try:
                assert harness.wait_for_new_log(mark, lambda s: s.endswith("|" + HANDSHAKE))
                assert peer.is_set(), "survivor did not request its peer from the guarded UI source"
            finally:
                panel.dispose()
                parent.dispose()
    lines = harness.read_log_lines()[mark:]
    check_lifecycle(lines, FULL_LIFECYCLE)
    assert sum("|panel|defer-offmain|" in s for s in lines) == 2, lines
    print("PASS forced worker: armed twice; first destroyed before UI; survivor created, handshook, hid; clean exit")


if __name__ == "__main__":
    run()
