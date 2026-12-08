"""Manual Linux panel-cost probe. Run with the selected office's pyuno Python.

Set DISPLAY, LO_PROGRAM, PLUGINHOST_PROFILE_DIR (fresh, private, OXT installed),
PLUGINHOST_LOG (new or empty), and PLUGINHOST_PORT (unused, default 2202).
Run: timeout --kill-after=20s 180s python3 tests/measure_panel_cost.py
"""

import math
import os
from pathlib import Path
import re
import socket
from statistics import median
import sys
import tempfile
import time


PROC = Path("/proc")
SETTLE_SECONDS = 3
POLL_SECONDS = 0.02
WARM_SWITCHES = 20


def report(message):
    print(message, flush=True)


def wait_for(description, ready, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if ready():
            return
        time.sleep(POLL_SECONDS)
    raise RuntimeError(f"timed out waiting for {description}")


def process_tree(root):
    """Map each descendant (including root) to (comm, parent PID, start ticks)."""
    processes = {}
    children = {}
    for path in PROC.iterdir():
        if not path.name.isdecimal():
            continue
        try:
            stat = (path / "stat").read_text(errors="replace")
        except FileNotFoundError:
            continue  # Exited between directory enumeration and stat.
        name, _, tail = stat.rpartition(")")
        fields = tail.split()
        pid, parent = int(path.name), int(fields[1])
        processes[pid] = (name.split("(", 1)[1], parent, int(fields[19]))
        children.setdefault(parent, []).append(pid)
    if root not in processes:
        raise RuntimeError(f"missing process tree root PID {root}")
    tree = {}
    pending = [root]
    while pending:
        pid = pending.pop()
        tree[pid] = processes[pid]
        pending.extend(children.get(pid, ()))
    return tree


def office_pid(launcher_pid):
    matches = [
        pid for pid, (name, _, _) in process_tree(launcher_pid).items()
        if name == "soffice.bin" and (PROC / str(pid) / "exe").readlink().name == "soffice.bin"
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one soffice.bin under PID {launcher_pid}, got {matches}")
    return matches[0]


def sample_pss(stage, root, previous=None, baseline=None):
    before = process_tree(root)
    rows = []
    for pid, (name, _, _) in sorted(before.items()):
        # Linux comm truncates these thread-group names to 15 bytes.
        role = {"WebKitNetworkPr": "WebKitNetworkProcess",
                "WebKitWebProces": "WebKitWebProcess"}.get(name, name)
        path = PROC / str(pid) / "smaps_rollup"
        match = re.search(r"^Pss:\s+(\d+) kB$", path.read_text(), re.MULTILINE)
        if not match:
            raise RuntimeError(f"{path} has no Pss field")
        rows.append((pid, role, int(match[1])))
    if process_tree(root) != before:
        raise RuntimeError(f"{stage} process tree changed during PSS sampling")
    total = sum(row[2] for row in rows)
    for pid, role, pss in rows:
        report(f"{stage} PID={pid} role={role} Pss={pss} KiB")
    baseline = total if baseline is None else baseline
    previous = total if previous is None else previous
    report(f"{stage} total Pss={total} KiB "
           f"delta-baseline={total - baseline:+d} KiB delta-previous={total - previous:+d} KiB")
    return total


def session_events(lines):
    panels = 0
    creations, handshakes = [], []
    for line in lines:
        _, module, event, *detail = line.split("|")
        if (module, event) == ("panel", "created"):
            panels += 1
        elif (module, event) == ("webhost", "created"):
            if (len(detail) != 3 or detail[0] != "hello"
                    or detail[1] in ("", "untitled") or detail[2] != "count=1"):
                raise RuntimeError(f"unexpected creation: {line}")
            creations.append(detail[1])
        elif (module, event) == ("protocol", "handshake"):
            if len(detail) != 2 or detail[0] != "hello" or detail[1] not in creations:
                raise RuntimeError(f"unexpected handshake: {line}")
            handshakes.append(detail[1])
        elif ((module == "webhost" and (event.startswith("destroyed") or event in (
                "session-closed", "process-terminated", "load-failed", "unavailable")))
                or (module, event) == ("panel", "disposed")):
            raise RuntimeError(f"panel lifecycle changed: {line}")
    if len(set(creations)) != len(creations) or handshakes != creations[:len(handshakes)]:
        raise RuntimeError(f"duplicate or mismatched sessions: {creations=} {handshakes=}")
    return panels, creations, handshakes


def run(harness, office, docs):
    office.start()
    root = office_pid(office.proc.pid)
    report(f"Connected to private office launcher PID={office.proc.pid} soffice.bin PID={root}")
    frames, property_decks, plugin_decks = [], [], []
    for index in range(1, 3):
        doc = office.new_document("writer")
        docs.append(doc)
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        sidebar = frame.getController().getSidebar()
        sidebar.setVisible(True)
        wait_for(f"Writer {index} sidebar visible", sidebar.isVisible)
        sidebar.showDecks(True)
        decks = sidebar.getDecks()
        properties = decks.getByName("PropertyDeck")
        plugin = decks.getByName("PluginHostDeck")
        if plugin.isActive():
            raise RuntimeError(f"Writer {index} restored PluginHostDeck before baseline")
        # LibreOffice toggles a visible deck closed if activated again.
        if not properties.isActive():
            properties.activate(True)
        wait_for(f"Writer {index} PropertyDeck active", properties.isActive)
        frames.append(frame)
        property_decks.append(properties)
        plugin_decks.append(plugin)
        report(f"Writer {index} sidebar open on PropertyDeck")

    def stage_sample(expected, stage, previous=None, baseline=None):
        report(f"{stage} settling for {SETTLE_SECONDS}s")
        time.sleep(SETTLE_SECONDS)
        panels, created, ready = session_events(harness.read_log_lines())
        if panels != expected or len(created) != expected or created != ready:
            raise RuntimeError(f"{stage} unexpected lifecycle: {panels=} {created=} {ready=}")
        for index, (properties, plugin) in enumerate(zip(property_decks, plugin_decks)):
            active = plugin.isActive() if index < expected else properties.isActive()
            inactive = properties.isActive() if index < expected else plugin.isActive()
            if not active or inactive:
                raise RuntimeError(f"{stage} unexpected active deck on Writer {index + 1}")
        report(f"{stage} {panels=} {created=} {ready=}")
        if office_pid(office.proc.pid) != root:
            raise RuntimeError("soffice.bin PID changed")
        return sample_pss(stage, root, previous, baseline)

    baseline = stage_sample(0, "baseline")
    previous = baseline
    for index, frame in enumerate(frames):
        frame.activate()
        if not property_decks[index].isActive() or plugin_decks[index].isActive():
            raise RuntimeError(f"Writer {index + 1} is already showing the plugin deck")
        report(f"Activating hello on Writer {index + 1}")
        started = time.monotonic()
        plugin_decks[index].activate(True)
        wait_for(f"Writer {index + 1} hello handshake",
                 lambda: len(session_events(harness.read_log_lines())[2]) >= index + 1)
        observed_ms = (time.monotonic() - started) * 1000
        if index == 0:
            report(f"cold first activation to observed handshake={observed_ms:.2f} ms "
                   f"(log poll={POLL_SECONDS * 1000:g} ms)")
        wait_for(f"Writer {index + 1} PluginHostDeck active", plugin_decks[index].isActive)
        previous = stage_sample(index + 1, ("one-ready", "two-ready")[index], previous, baseline)

    frames[0].activate()
    properties, plugin = property_decks[0], plugin_decks[0]
    if properties.isActive() or not plugin.isActive():
        raise RuntimeError("Writer 1 PluginHostDeck must be active before warm switches")
    timings = []
    report("Warm switch endpoint is UNO XDeck.isActive(). Paint is unmeasured.")
    for index in range(WARM_SWITCHES):
        properties.activate(True)
        wait_for("PropertyDeck active", properties.isActive)
        if plugin.isActive():
            raise RuntimeError("PluginHostDeck was active before the warm return")
        started = time.monotonic()
        plugin.activate(True)
        wait_for("PluginHostDeck active", plugin.isActive)
        elapsed_ms = (time.monotonic() - started) * 1000
        if properties.isActive():
            raise RuntimeError("PropertyDeck stayed active after the warm return")
        timings.append(elapsed_ms)
        report(f"warm {index + 1:02d}/{WARM_SWITCHES}: {elapsed_ms:.2f} ms")
    panels, created, ready = session_events(harness.read_log_lines())
    if panels != 2 or len(created) != 2 or created != ready:
        raise RuntimeError(f"unexpected lifecycle after warm returns: {panels=} {created=} {ready=}")
    p95 = sorted(timings)[math.ceil(0.95 * len(timings)) - 1]
    report(f"warm summary (ms): median={median(timings):.2f} p95={p95:.2f} "
           f"(nearest rank) max={max(timings):.2f}")


def main():
    if sys.argv[1:] == ["--help"]:
        print(__doc__)
        return
    if sys.argv[1:] or sys.platform != "linux":
        raise RuntimeError("run this Linux probe with no arguments, or use --help")
    profile = Path(os.environ["PLUGINHOST_PROFILE_DIR"]).resolve(strict=True)
    if not profile.is_dir() or (profile / ".lock").exists():
        raise RuntimeError(f"profile must be an unused private directory: {profile}")
    log = Path(os.environ["PLUGINHOST_LOG"]).resolve()
    if log.exists() and (not log.is_file() or log.stat().st_size):
        raise RuntimeError(f"probe needs a new or empty log: {log}")
    log.touch()
    os.environ["PLUGINHOST_LOG"] = str(log)
    os.environ["PLUGINHOST_PROFILE_DIR"] = str(profile)
    os.environ["PLUGINHOST_PLUGINS_DIR"] = str(Path(__file__).resolve().with_name("plugins"))
    os.environ["PLUGINHOST_PLUGIN"] = "hello"
    for key in ("PLUGINHOST_TEST_MODE", "PLUGINHOST_TEST_SERVICE"):
        os.environ.pop(key, None)

    import harness

    with socket.socket() as port:
        port.bind(("127.0.0.1", harness.PORT))  # Fail before UNO can connect to another office.
    docs = []
    with tempfile.TemporaryDirectory(prefix="panel-cost-") as data:
        os.environ["PLUGINHOST_DATA_DIR"] = data
        office = harness.Office()
        try:
            run(harness, office, docs)
        finally:
            for doc in reversed(docs):
                try:
                    doc.close(True)
                except Exception as exc:
                    report(f"document teardown: {exc}")
            try:
                office.stop()
            except Exception as exc:
                report(f"office teardown: {exc}")


if __name__ == "__main__":
    main()
