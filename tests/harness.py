"""Test harness for pluginhost prototype P-1.

Runs a LibreOffice instance with an isolated profile, connects over UNO,
opens documents, and reads the plugin log. Requires the python interpreter
shipped with LibreOffice (program\\python.exe) because it imports `uno`.

Environment (set by scripts\\env.ps1):
  LO_PROGRAM                LibreOffice program directory
  PLUGINHOST_PROFILE_DIR    isolated user profile directory
  PLUGINHOST_LOG            log file the extension appends to
"""
from contextlib import suppress
import os
import subprocess
import sys
import time
from pathlib import Path

PORT = int(os.environ.get("PLUGINHOST_PORT", "2202"))


def _ensure_ure_bootstrap():
    # The pyuno client must bootstrap its type description manager from the same
    # LibreOffice tree it talks to. Without URE_BOOTSTRAP the local bootstrap and
    # the remote server can mismatch and every remote createInstance kills the
    # URP bridge ("Binary URP bridge disposed during call").
    if os.name != "nt" and not os.environ.get("URE_BOOTSTRAP"):
        fundamental = os.path.join(_lo_program(), "fundamentalrc")
        if os.path.isfile(fundamental):
            os.environ["URE_BOOTSTRAP"] = "vnd.sun.star.pathname:" + fundamental


def _lo_program():
    p = os.environ.get("LO_PROGRAM")
    if not p or not os.path.isdir(p):
        raise RuntimeError("LO_PROGRAM is not set or missing. Run scripts\\env.ps1 first.")
    return p


def _soffice_executable():
    override = os.environ.get("LO_EXECUTABLE")
    if override:
        return override
    name = "soffice.exe" if os.name == "nt" else "soffice"
    return os.path.join(_lo_program(), name)


def profile_arg():
    return "-env:UserInstallation=" + Path(os.environ["PLUGINHOST_PROFILE_DIR"]).resolve().as_uri()


_ensure_ure_bootstrap()


sys.path.insert(0, _lo_program())
import uno  # noqa: E402  (LibreOffice's python only)


def _require_linux_display():
    if os.name == "nt":
        return
    display = os.environ.get("DISPLAY")
    if not display:
        raise RuntimeError("DISPLAY is not set. Linux panel tests need an X11 or XWayland session.")


def linux_plugin_environment():
    """The variables the panel reads; subprocess.Popen drops the parent's last profile exports."""
    env = dict(os.environ)
    if Path(_soffice_executable()).resolve().name != "aoffice":
        env.setdefault("SAL_USE_VCLPLUGIN", "gtk3")
    env.setdefault("GDK_BACKEND", "x11")
    return env


def _import_uno():
    # uno.py lives in the LibreOffice program directory. This must run at module import time:
    # UNO builds its exception classes in the namespace of the importing module, and importing
    # inside a function made tracebacks print "harness.com.sun.star..." instead of "uno.com...".
    return uno


class Office:
    """Starts soffice headless=False (panels need a real window) and connects to it."""

    def __init__(self):
        self.proc = None
        self.desktop = None
        self.uno = _import_uno()

    def start(self, timeout=60):
        _require_linux_display()
        soffice = _soffice_executable()
        accept = f"socket,host=localhost,port={PORT};urp;"
        self.proc = subprocess.Popen(
            [soffice, "--norestore", "--nologo", "--nodefault",
             profile_arg(),
             f"--accept={accept}"],
            env=None if os.name == "nt" else linux_plugin_environment())
        local = self.uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", local)
        deadline = time.time() + timeout
        last_err = None
        while time.time() < deadline:
            try:
                ctx = resolver.resolve(f"uno:socket,host=localhost,port={PORT};urp;StarOffice.ComponentContext")
                smgr = ctx.ServiceManager
                self.desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
                self.ctx = ctx
                return self
            except Exception as e:  # noqa: BLE001 - connection retries
                last_err = e
                time.sleep(0.5)
        self.stop()
        raise RuntimeError(f"could not connect to soffice within {timeout}s: {last_err}")

    def new_document(self, kind):
        url = {"writer": "private:factory/swriter", "calc": "private:factory/scalc"}[kind]
        return self.desktop.loadComponentFromURL(url, "_blank", 0, ())

    def stop(self):
        try:
            if self.desktop is not None:
                self.desktop.terminate()
        except Exception:  # noqa: BLE001
            pass
        if self.proc is not None:
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None


class _CheckedOffice:
    # A generator context manager assigns __traceback__ on exceptions. PyUNO
    # treats that assignment as a UNO struct write and masks the original error.
    def __init__(self, timeout):
        self.timeout = timeout

    def dump_names(self):
        return {dump.name for dump in self.crash_dir.glob("*.dmp")}

    @staticmethod
    def report(message, *args):
        with suppress(BaseException):
            print(message.format(*args), file=sys.stderr, flush=True)

    def stop_after_failure(self):
        try:
            self.office.stop()
        except BaseException as error:
            self.report("Office cleanup failed: {}", error)

    def __enter__(self):
        self.crash_dir = Path(os.environ["PLUGINHOST_PROFILE_DIR"]).resolve() / "crash"
        self.existing_dumps = self.dump_names()
        self.office = Office()
        try:
            self.office.start(timeout=self.timeout)
        except BaseException:
            self.stop_after_failure()
            raise
        self.proc = self.office.proc
        return self.office

    def shutdown_details(self):
        return self.proc.poll(), sorted(self.dump_names() - self.existing_dumps)

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.stop_after_failure()
            try:
                self.report("Office shutdown after test failure: status={}, new dumps={}", *self.shutdown_details())
            except BaseException as error:
                self.report("Office shutdown diagnostics failed: {}", error)
            return False

        self.office.stop()
        status, new_dumps = self.shutdown_details()
        if status != 0 or new_dumps:
            raise RuntimeError(f"Office shutdown failed: status={status}, new dumps={new_dumps}")


def checked_office(timeout=30):
    """Own an office and require a clean exit and no new dumps after a passing test."""
    return _CheckedOffice(timeout)


def select_all_text(doc):
    """Writer helper: replaces the body with text and selects it all through the view cursor."""
    doc.getText().setString("abc")
    cursor = doc.getCurrentController().getViewCursor()
    cursor.gotoStart(False)
    cursor.gotoEnd(True)


def cell_string(doc, sheet_index, address):
    sheet = doc.getSheets().getByIndex(sheet_index)
    return sheet.getCellRangeByName(address).getString()


def sheet(doc, index=0):
    """The sheet a Calc gate reads."""
    return doc.getSheets().getByIndex(index)


def wait_cell(doc, address, prefix=None, timeout=45, exact=False):
    """Polls one sheet-0 cell until its string matches `prefix`.

    The match is a prefix test unless `exact` is set, in which case the whole string must equal
    `prefix`. With `prefix` None, any non-empty cell matches.

    Returns the cell string, or None on timeout. The shared polling loop behind Calc gates; the
    caller keeps every editor-specific assertion.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = cell_string(doc, 0, address)
        if value and (prefix is None or (value == prefix if exact else value.startswith(prefix))):
            return value
        time.sleep(0.5)
    return None


def read_log_lines():
    path = os.environ.get("PLUGINHOST_LOG")
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        return [line.rstrip("\n") for line in f]


def log_mark():
    """A stable offset for assertions that must ignore earlier runs in an appended log."""
    return len(read_log_lines())


def wait_for_log(predicate, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        lines = read_log_lines()
        hit = [l for l in lines if predicate(l)]
        if hit:
            return hit
        time.sleep(0.5)
    return []


def wait_for_new_log(mark, predicate, timeout=30):
    """Waits for a matching line appended at or after `mark`."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        hit = [l for l in read_log_lines()[mark:] if predicate(l)]
        if hit:
            return hit
        time.sleep(0.5)
    return []


def dispatch(office, frame, command_url):
    """Runs a .uno: command on a frame via com.sun.star.frame.DispatchHelper."""
    helper = office.ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.frame.DispatchHelper", office.ctx)
    # OnMainThread=True: the dispatch runs on the main thread (this call arrives on a remote URP thread).
    pv = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    pv.Name = "OnMainThread"
    pv.Value = True
    helper.executeDispatch(frame, command_url, "", 0, (pv,))


def show_sidebar_deck(office, frame, deck_id="PluginHostDeck"):
    """Makes the sidebar show the given deck.

    The `.uno:SidebarDeck.*` dispatch does not switch decks over URP on 25.2 (measured:
    only the restore fallback works), so the controller API is tried first and the dispatch
    is kept as a fallback for older trees where it is the working route.
    """
    unavailable = False
    try:
        controller = frame.getController()
        sidebar = controller.getSidebar()
        if sidebar:
            decks = sidebar.getDecks()
            unavailable = deck_id not in decks.getElementNames()
            if not unavailable:
                decks.getByName(deck_id).activate(True)
                return
    except Exception:  # noqa: BLE001 - fall back to the dispatch route
        pass
    if unavailable:
        # 7.5.3.2 Impress aborts if the missing PluginHostDeck is dispatched.
        raise RuntimeError(f"Sidebar deck {deck_id} is not registered for this frame")
    dispatch(office, frame, f".uno:SidebarDeck.{deck_id}")
