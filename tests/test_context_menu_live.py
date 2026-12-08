"""Gate: AddContextMenuItem/UpdateContextMenuItem render and click a real native Calc menu entry.

Why this exists
---------------
`docs/API_COVERAGE.csv` marked `M2064 AddContextMenuItem` DONE on a JS-only unit test while
`M2075 UpdateContextMenuItem` was TODO, and the only physical gate (`tests/test_stage15.py`) pins the
unmodified upstream `context_menu_example`, which is absent from the pinned marketplace corpus
(`82f3349`). So neither row had a live proof of the *rendered* menu. This gate supplies one without
the missing sample, using the same physical right-click + AT-SPI observation that `test_stage15.py`
uses for the upstream example.

What it proves (the full chain, not an API reply)
-------------------------------------------------
1. the page's `AddContextMenuItem` / `UpdateContextMenuItem` reach the native cache
   (`protocol|contextMenu|<id>|items=1`, twice; the Update replaces the list, so one item remains);
2. a physical right-click in the grid runs the native interceptor (`ctxmenu|returned`), and
   LibreOffice exposes the plugin's item as a VISIBLE, SHOWING menu entry via AT-SPI;
3. a physical click on that entry dispatches `vnd.pluginhost:<pluginId>:live-update`
   (src/menu_dispatch.cxx -> `ctxmenu|click|…|live-update`) and the page callback writes B1;
4. the Add handler is still wired after Update: the internal `MenuDispatch` dispatch of `live-add`
   writes A1.

The physical legs need `xdotool` and an AT-SPI interpreter (`PLUGINHOST_ATSPI_PYTHON`, default
`/usr/bin/python3`, which must import `pyatspi`).
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "context-menu-live"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
REGISTER = "|protocol|contextMenu|" + PLUGIN + "|items=1"
CLICK = "|ctxmenu|click|"
SCHEME = "vnd.pluginhost:"
# The Update call replaces the whole list, so the renderable item is the Update's item.
MENU_LABEL = "Live update"

# AT-SPI helper: exit 0 and print "<x> <y> <w> <h>" for a visible+showing menu item, else exit 3.
_ATSPI_FIND = r"""
import sys, time
import pyatspi
from gi.repository import GLib
label = sys.argv[1]
def scan(node, depth=0):
    try:
        if node.getRole() == pyatspi.ROLE_MENU_ITEM:
            st = node.getState()
            if st.contains(pyatspi.STATE_VISIBLE) and st.contains(pyatspi.STATE_SHOWING) and node.name == label:
                e = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                return (e.x, e.y, e.width, e.height)
        if depth < 24:
            for i in range(min(node.childCount, 200)):
                try:
                    r = scan(node[i], depth + 1)
                except (GLib.Error, IndexError, NotImplementedError):
                    continue
                if r:
                    return r
    except (GLib.Error, NotImplementedError):
        pass
    return None
deadline = time.monotonic() + 6
while time.monotonic() < deadline:
    r = scan(pyatspi.Registry.getDesktop(0))
    if r:
        print("%d %d %d %d" % r); sys.exit(0)
    time.sleep(0.1)
sys.exit(3)
"""


def _sys_env():
    # The office Python launcher injects private libs into children; strip them for the system tools.
    return {k: v for k, v in os.environ.items()
            if not k.startswith("PYTHON") and k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}


def _xdotool(*args, timeout=6):
    subprocess.run(["xdotool", *args], check=True, timeout=timeout, env=_sys_env())


def _atspi_point(label, timeout=8):
    """Poll AT-SPI until the visible menu item is found; return its centre (x, y) or None."""
    py = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
    deadline = time.time() + timeout
    while time.time() < deadline:
        p = subprocess.run([py, "-I", "-c", _ATSPI_FIND, label],
                           env=_sys_env(), capture_output=True, text=True, timeout=12)
        if p.returncode == 0 and p.stdout.strip():
            x, y, w, h = map(int, p.stdout.split())
            return x + w // 2, y + h // 2
        time.sleep(0.3)
    return None


def _calc_window():
    out = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "LibreOffice Calc$"],
                         capture_output=True, text=True, env=_sys_env(), timeout=6)
    return (out.stdout.strip().splitlines() or [""])[0]


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _calc_pass(office):
    print("[phase] new calc document", flush=True)
    doc = office.new_document("calc")
    try:
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        sheet = harness.sheet(doc)
        sheet.getCellRangeByName("A1").setString("")
        sheet.getCellRangeByName("B1").setString("")
        mark = harness.log_mark()
        print("[phase] opening PluginHostDeck", flush=True)
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        assert harness.wait_for_new_log(mark, lambda l: HANDSHAKE in l, timeout=30), "no handshake"

        # 1. Both registrations reach the native cache. init() fires Add then Update back-to-back,
        # so both items=1 lines may already be present: wait for the COUNT, not a second mark.
        print("[phase] waiting for 2 contextMenu registrations", flush=True)
        deadline = time.time() + 30
        regs = []
        while time.time() < deadline:
            regs = [l for l in harness.read_log_lines()[mark:] if REGISTER in l]
            if len(regs) >= 2:
                break
            time.sleep(0.5)
        assert len(regs) >= 2, f"expected Add+Update registrations, saw {len(regs)}: {regs}"
        assert harness.wait_for_new_log(mark, lambda l: "|ctxmenu|attached" in l, timeout=15), "no interceptor attach"

        # 2/3/4a. Internal dispatch leg (deterministic): the Add handler survived the Update.
        print("[phase] dispatch live-add (internal)", flush=True)
        harness.dispatch(office, frame, f"{SCHEME}{PLUGIN}:live-add")
        assert harness.wait_for_new_log(
            mark, lambda l: CLICK in l and l.rstrip().endswith("|live-add"), timeout=15), "no ctxmenu|click for live-add"
        assert harness.wait_cell(doc, "A1", prefix="add:", timeout=20) == "add:live-add", \
            f"A1 = {harness.cell_string(doc, 0, 'A1')!r}"

        # 2/3/4b. Physical leg: right-click raises the real native menu; AT-SPI must SEE the plugin
        # item; clicking it must dispatch the click back to the page and write B1.
        print("[phase] raising Calc and physically right-clicking", flush=True)
        wid = _calc_window()
        assert wid, "LibreOffice Calc window not found by xdotool"
        _xdotool("windowraise", wid, "windowfocus", wid)
        time.sleep(0.5)
        geo = subprocess.run(["xdotool", "getwindowgeometry", "--shell", wid],
                             capture_output=True, text=True, env=_sys_env(), timeout=6).stdout
        vals = dict(line.split("=") for line in geo.strip().splitlines() if "=" in line)
        px = int(vals.get("X", 0)) + int(vals.get("WIDTH", 800)) // 2
        py = int(vals.get("Y", 0)) + int(vals.get("HEIGHT", 600)) // 2
        menu_mark = harness.log_mark()
        _xdotool("mousemove", str(px), str(py))
        time.sleep(0.2)
        _xdotool("click", "--delay", "0", "3")
        try:
            assert harness.wait_for_new_log(menu_mark, lambda l: "|ctxmenu|returned|" in l, timeout=8), \
                "physical right-click did not invoke the native context-menu interceptor"
            print("[phase] interceptor ran; looking for the visible menu item via AT-SPI", flush=True)
            point = _atspi_point(MENU_LABEL, timeout=8)
            assert point, f"AT-SPI did not expose a visible menu item {MENU_LABEL!r} (item not rendered)"
            print(f"[phase] visible menu item at {point}; clicking it", flush=True)
            click_mark = harness.log_mark()
            _xdotool("mousemove", str(point[0]), str(point[1]), "click", "1")
            assert harness.wait_for_new_log(
                click_mark, lambda l: CLICK in l and l.rstrip().endswith("|live-update"), timeout=10), \
                "physical click on the visible item did not dispatch ctxmenu|click|live-update"
            assert harness.wait_cell(doc, "B1", prefix="update:", timeout=20) == "update:live-update", \
                f"B1 = {harness.cell_string(doc, 0, 'B1')!r}"
        finally:
            try:
                _xdotool("key", "Escape", timeout=3)  # close the menu even on failure
            except Exception:  # noqa: BLE001 - teardown best effort
                pass

        report = {
            "A1": harness.cell_string(doc, 0, "A1"),
            "B1": harness.cell_string(doc, 0, "B1"),
        }
    finally:
        _close(doc)

    ok = report.get("A1") == "add:live-add" and report.get("B1") == "update:live-update"
    if not ok:
        raise RuntimeError(f"context-menu gate failed: {report}")
    return report


def run():
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"context_menu_live: FAIL: {err}")
    print("context_menu_live: PASS")
