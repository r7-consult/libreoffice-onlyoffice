"""Manual Linux gate for the unmodified context_menu_example's Replace text.

Run with the selected office's Python and harness environment on a private X11
display with a session bus and accessibility enabled. PLUGINHOST_PLUGINS_DIR
must contain the pinned upstream example. Set PLUGINHOST_ATSPI_PYTHON to a
system interpreter with pyatspi if the default /usr/bin/python3 lacks it.
Use --measure-menu to time from the start of the xdotool right-click command
to the first AT-SPI observation across 20 trials before the functional proof.
"""

import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time


PLUGIN = "context_menu_example"
BEFORE = "before sample after"
SELECTED = "sample"
EXPECTED = "before Hello World! after"
MENU_LABEL = "Replace text"
MENU_TRIALS = 20


def atspi_finder(target, *, tolerate_stale=True, popup_first_root=None):
    import pyatspi
    from gi.repository import GLib

    def bounds(node):
        role = pyatspi.ROLE_MENU_ITEM if target == "menu" else pyatspi.ROLE_PARAGRAPH
        if node.getRole() != role:
            return None
        state = node.getState()
        if not (state.contains(pyatspi.STATE_VISIBLE) and state.contains(pyatspi.STATE_SHOWING)):
            return None
        if target == "menu":
            if node.name == MENU_LABEL:
                return node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
        else:
            text = node.queryText()
            if text.getText(0, -1) == BEFORE and text.getNSelections() == 1:
                start, end = text.getSelection(0)
                if text.getText(start, end) == SELECTED:
                    return text.getCharacterExtents((start + end) // 2, pyatspi.DESKTOP_COORDS)
        return None

    def find_point(node):
        try:
            rect = bounds(node)
            if rect is not None:
                x, y, width, height = rect
                if min(x, y) >= 0 and min(width, height) > 0:
                    return x + width // 2, y + height // 2, height
            children = node
            if node is popup_first_root:
                # GTK can expose the popup as a sibling of the main Writer frame.
                try:
                    children = sorted(node, key=lambda child: child.getRole() == pyatspi.ROLE_FRAME)
                except (GLib.Error, NotImplementedError):
                    # Preserve the ordinary traversal if a child vanishes while sorting.
                    pass
            for child in children:
                point = find_point(child)
                if point is not None:
                    return point
        except (GLib.Error, NotImplementedError):
            # Popup children can disappear while GTK rebuilds the menu.
            if not tolerate_stale:
                raise
        return None

    return find_point


def atspi_point(target):
    import pyatspi

    find_point = atspi_finder(target)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        point = find_point(pyatspi.Registry.getDesktop(0))
        if point is not None:
            print(*point)
            return
        time.sleep(0.1)
    missing = f"visible menu item {MENU_LABEL!r}" if target == "menu" else f"selected glyph in {SELECTED!r}"
    raise RuntimeError(f"AT-SPI did not expose a screen position for {missing}")


def system_environment():
    # LibreOffice's Python launcher feeds private libraries into child processes.
    return {key: value for key, value in os.environ.items()
            if not key.startswith("PYTHON") and key not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}


def system_command(*args, timeout=5):
    result = subprocess.run(args, env=system_environment(), timeout=timeout, capture_output=True, text=True)
    if result.returncode:
        detail = result.stderr.strip().splitlines()
        raise RuntimeError(f"{' '.join(args)} exited {result.returncode}: {detail[-1] if detail else 'no error output'}")
    return result.stdout.strip()


def screen_point(target):
    python = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
    result = system_command(python, "-I", str(Path(__file__).resolve()),
                            "--atspi-point", target, timeout=12)
    x, y, height = map(int, result.split())
    return x, y, height


def select_word_physically(cursor):
    x, y, glyph_height = screen_point("selection")
    candidates = []
    for offset in (0, 1, -1, 2, -2):
        candidate_y = y + offset * glyph_height
        if candidate_y < 0:
            continue
        cursor.gotoStart(False)  # Clear the UNO selection before testing physical input.
        system_command("xdotool", "mousemove", str(x), str(candidate_y),
                       "click", "--repeat", "2", "--delay", "80", "1")
        # Let Writer process both clicks and separate this attempt from the next.
        time.sleep(0.6)
        selected = cursor.getString()
        if selected == SELECTED:
            return x, candidate_y
        candidates.append((candidate_y, selected))
    raise RuntimeError(f"physical double-clicks at x={x} did not select {SELECTED!r}: {candidates!r}")


def measure_menu_trials(x, y):
    import pyatspi
    from gi.repository import GLib

    registry = pyatspi.Registry
    find_selection = atspi_finder("selection")
    root = next((app for app in registry.getDesktop(0) if find_selection(app)), None)
    if root is None:
        raise RuntimeError("AT-SPI could not locate the verified Writer selection")
    find_menu = atspi_finder("menu", tolerate_stale=False, popup_first_root=root)

    def wait_for_menu(present, deadline):
        error = None
        while time.monotonic() < deadline:
            try:
                found = find_menu(root) is not None
                observed_at = time.monotonic()
                error = None
            except (GLib.Error, NotImplementedError) as scan_error:
                error = scan_error
            else:
                if found == present and observed_at <= deadline:
                    return observed_at
            time.sleep(0.01)
        if error is not None:
            raise RuntimeError("AT-SPI scan failed at the deadline") from error
        return None

    if wait_for_menu(False, time.monotonic() + 2) is None:
        raise RuntimeError("Replace text was already visible before measurement")

    observed = []
    misses = errors = 0
    next_click_at = time.monotonic()
    try:
        for trial in range(1, MENU_TRIALS + 1):
            # Keep right-clicks at least 0.8 s apart to avoid GTK double-click
            # handling. This wait is outside the observation interval.
            remaining = next_click_at - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
            click_command_ms = None
            try:
                system_command("xdotool", "mousemove", str(x), str(y), timeout=1)
                start = time.monotonic()
                try:
                    system_command("xdotool", "click", "--delay", "0", "3", timeout=2)
                finally:
                    click_finished = time.monotonic()
                    click_command_ms = (click_finished - start) * 1000
                    next_click_at = click_finished + 0.8
                found = wait_for_menu(True, start + 2)
            except Exception as error:
                errors += 1
                outcome = f"error={error!r}"
            else:
                if found is None:
                    misses += 1
                    outcome = "miss"
                else:
                    latency = (found - start) * 1000
                    observed.append(latency)
                    outcome = f"observed_ms={latency:.3f}"
            if click_command_ms is not None:
                outcome += f" click_command_ms={click_command_ms:.3f}"
            print(f"menu trial={trial}/{MENU_TRIALS} {outcome}", flush=True)
            system_command("xdotool", "key", "Escape", timeout=1)
            if wait_for_menu(False, time.monotonic() + 2) is None:
                raise RuntimeError(f"Replace text still visible after Escape on trial {trial}")
    finally:
        ordered = sorted(observed)
        stats = "median_ms=n/a p95_ms=n/a max_ms=n/a"
        if ordered:
            p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
            stats = f"median_ms={statistics.median(ordered):.3f} p95_ms={p95:.3f} max_ms={ordered[-1]:.3f}"
        print(f"menu summary observed={len(ordered)}/{MENU_TRIALS} "
              f"misses={misses} errors={errors} {stats}", flush=True)
    return len(observed) == MENU_TRIALS and misses == errors == 0


def run(*, measure_menu=False):
    import harness

    os.environ["PLUGINHOST_PLUGIN"] = PLUGIN
    office = harness.Office()
    doc = None
    observed = None
    menu_open = False
    phase = "starting isolated Writer"
    start = harness.log_mark()

    def require_log(mark, fragment, timeout, *, exact=False):
        def matches(line):
            event = line.partition("|")[2]
            return event == fragment if exact else event.startswith(fragment)

        lines = harness.wait_for_new_log(mark, matches, timeout=timeout)
        if not lines:
            raise RuntimeError(f"missing fresh log event {fragment!r}")
        return lines[0].partition("|")[2]

    try:
        office.start()
        doc = office.new_document("writer")
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        doc.getText().setString(BEFORE)
        phase = "loading the pinned upstream plugin"
        frame.activate()
        controller.getSidebar().getDecks().getByName("PluginHostDeck").activate(True)
        handshake = require_log(start, f"protocol|handshake|{PLUGIN}|", 30)
        session = handshake.removeprefix("protocol|handshake|")
        require_log(start, f"protocol|contextMenu|{PLUGIN}|items=", 10)

        phase = "raising Writer and selecting the sample word"
        writer, = system_command("xdotool", "search", "--onlyvisible", "--name",
                                 "LibreOffice Writer$").splitlines()
        system_command("xdotool", "windowraise", writer, "windowfocus", writer)
        cursor = controller.getViewCursor()

        def prime_selection():
            cursor.gotoStart(False)
            cursor.goRight(BEFORE.index(SELECTED), False)
            cursor.goRight(len(SELECTED), True)
            if cursor.getString() != SELECTED:
                raise RuntimeError(f"Writer selection is {cursor.getString()!r}, expected {SELECTED!r}")

        prime_selection()

        phase = "confirming a physical double-click selects the sample word"
        x, y = select_word_physically(cursor)
        measurement_ok = True
        if measure_menu:
            phase = "measuring first AT-SPI menu observation after physical right-clicks"
            helper = os.environ.get("PLUGINHOST_ATSPI_PYTHON", "/usr/bin/python3")
            try:
                subprocess.run([helper, "-I", str(Path(__file__).resolve()),
                                "--atspi-measure", str(x), str(y)], env=system_environment(),
                               timeout=110, check=True)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"stage15 menu measurement error: {error}", file=sys.stderr, flush=True)
                measurement_ok = False
                system_command("xdotool", "key", "Escape")
            phase = "confirming the physical selection after measurement"
            prime_selection()
            select_word_physically(cursor)

        phase = "opening Writer's context menu at the verified point"
        menu_open = True
        system_command("xdotool", "click", "3")
        phase = f"clicking the visible {MENU_LABEL!r} item"
        before_click = harness.log_mark()
        x, y, _ = screen_point("menu")
        system_command("xdotool", "mousemove", str(x), str(y), "click", "1")
        require_log(before_click, f"ctxmenu|click|{session}|replace_text", 8, exact=True)
        menu_open = False

        phase = "checking the exact Writer body"
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            observed = doc.getText().getString()
            if observed == EXPECTED:
                proof = "stage15 functional proof" if measure_menu else "stage15"
                print(f"{proof} PASS. Writer body = {observed!r}")
                return measurement_ok
            time.sleep(0.1)
        raise AssertionError(f"expected {EXPECTED!r}")
    except Exception as error:  # noqa: BLE001 - record the first failed boundary
        print(f"stage15 FAIL while {phase}: {error}", file=sys.stderr, flush=True)
        if doc is not None:
            try:
                if menu_open:
                    system_command("xdotool", "key", "Escape")
                observed = doc.getText().getString()
            except Exception:  # noqa: BLE001 - keep the first failure
                pass
        print(f"Writer body = {observed!r}" if observed is not None else "Writer body unavailable",
              file=sys.stderr, flush=True)
        return False
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()


if __name__ == "__main__":
    usage = "usage: test_stage15.py [--measure-menu | --atspi-point {menu,selection}]"
    if len(sys.argv) == 3 and sys.argv[1] == "--atspi-point" and sys.argv[2] in ("menu", "selection"):
        atspi_point(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "--atspi-measure":
        sys.exit(0 if measure_menu_trials(*map(int, sys.argv[2:])) else 1)
    elif sys.argv[1:] in ([], ["--measure-menu"]):
        sys.exit(0 if run(measure_menu=len(sys.argv) > 1) else 1)
    elif sys.argv[1:] in (["-h"], ["--help"]):
        print(usage)
        print(f"--measure-menu: observe {MENU_TRIALS} xdotool right-click trials via AT-SPI "
              "with at least 0.8 s between clicks.")
    else:
        sys.exit(usage)
