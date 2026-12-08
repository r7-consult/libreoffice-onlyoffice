"""Manual Linux probe: how much memory does one more QuickJS realm per open document cost?

Realms are created lazily (``engineFor`` is only reached from ``run``), so a document only owns one
after it executes a ``callCommand``. Each realm sets a 256 MiB *ceiling*
(``src/command_engine.cxx:135``), not an allocation; this probe reports the measured PSS delta.

Method: one office, open Calc documents one at a time with the ``engine-isolation`` fixture attached,
wait for the command to run (B1 written), settle, and sample the total PSS of the office process
tree. The delta between consecutive documents is the marginal cost of one more browser session plus
its realm.

Run with the selected office's pyuno Python. Set DISPLAY, LO_PROGRAM, PLUGINHOST_PROFILE_DIR (fresh,
private, OXT installed), PLUGINHOST_LOG (new or empty), PLUGINHOST_PORT (unused), PLUGINHOST_PLUGIN,
PLUGINHOST_PLUGINS_DIR.
Run: timeout --kill-after=20s 300s python3 tests/measure_realm_cost.py
"""
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PROC = Path("/proc")
SETTLE_SECONDS = 3
DOCUMENTS = 5
PLUGIN = os.environ.get("PLUGINHOST_PLUGIN", "engine-isolation")


def _process_tree(root):
    children = {}
    for entry in PROC.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
        except OSError:
            continue
        fields = stat.rsplit(")", 1)[1].split()
        children.setdefault(int(fields[1]), []).append(int(entry.name))
    tree, pending = {}, [root]
    while pending:
        pid = pending.pop()
        if pid in tree:
            continue
        try:
            name = (PROC / str(pid) / "comm").read_text().strip()
        except OSError:
            continue
        tree[pid] = name
        pending.extend(children.get(pid, ()))
    return tree


def _office_pid(launcher_pid):
    matches = [pid for pid, name in _process_tree(launcher_pid).items() if name == "soffice.bin"]
    if len(matches) != 1:
        raise RuntimeError(f"expected one soffice.bin under PID {launcher_pid}, got {matches}")
    return matches[0]


def _total_pss(root):
    before = dict(_process_tree(root))
    rows = []
    for pid in sorted(before):
        text = (PROC / str(pid) / "smaps_rollup").read_text()
        match = re.search(r"^Pss:\s+(\d+) kB$", text, re.MULTILINE)
        if not match:
            raise RuntimeError(f"{PROC / str(pid) / 'smaps_rollup'} has no Pss field")
        rows.append((pid, before[pid], int(match[1])))
    if _process_tree(root) != before:
        raise RuntimeError("process tree changed during PSS sampling")
    return sum(row[2] for row in rows), rows




def run():
    for name in ("PLUGINHOST_PLUGIN", "PLUGINHOST_LOG", "PLUGINHOST_PROFILE_DIR"):
        assert os.environ.get(name), f"Set {name}"
    assert PLUGIN, "Set PLUGINHOST_PLUGIN"

    samples = []
    docs = []
    with harness.checked_office(timeout=30) as office:
        try:
            root = _office_pid(office.proc.pid)
            time.sleep(SETTLE_SECONDS)
            baseline, _ = _total_pss(root)
            samples.append({"documents": 0, "total_kib": baseline, "delta_kib": 0})

            for index in range(1, DOCUMENTS + 1):
                mark = harness.log_mark()
                doc = office.new_document("calc")
                docs.append(doc)
                frame = doc.getCurrentController().getFrame()
                frame.activate()
                harness.show_sidebar_deck(office, frame, "PluginHostDeck")
                handshakes = harness.wait_for_new_log(
                    mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
                if not handshakes:
                    raise RuntimeError(f"no {PLUGIN} handshake for document {index}")
                # engine-isolation runs a callCommand on init and writes B1, proving its realm
                # exists; hello never runs one outside test mode, so it opens no realm. Waiting on
                # B1 only when asked keeps this probe usable as an A/B control.
                if os.environ.get("PLUGINHOST_WAIT_B1") == "1" and not harness.wait_cell(doc, "B1"):
                    raise RuntimeError(f"document {index} never ran its command")
                time.sleep(SETTLE_SECONDS)
                total, rows = _total_pss(root)
                samples.append({
                    "documents": index,
                    "total_kib": total,
                    "delta_kib": total - samples[-1]["total_kib"],
                    "roles": [{"pid": pid, "name": name, "pss_kib": pss} for pid, name, pss in rows],
                })
                print(f"documents={index} total_pss={total} KiB "
                      f"marginal={total - samples[-2]['total_kib']} KiB", flush=True)
        finally:
            for doc in reversed(docs):
                try:
                    doc.setModified(False)
                    doc.close(True)
                except Exception:  # noqa: BLE001 - best effort during teardown
                    pass

    marginals = [s["delta_kib"] for s in samples[1:]]
    summary = {
        "documents": DOCUMENTS,
        "baseline_kib": baseline,
        "marginal_kib": marginals,
        "mean_marginal_kib": sum(marginals) // len(marginals) if marginals else 0,
        "realm_ceiling_kib": 256 * 1024,
    }
    print(json.dumps(summary, indent=2))
    return True


if __name__ == "__main__":
    ok = run()
    print("realm-cost:", "MEASURED" if ok else "FAILED")
    sys.exit(0 if ok else 1)
