"""Stage 11 gate (draft): plugin menu-item attach latency.

Pass:
  - median latency over 20 sequential attach cycles from `panel|created` to
    `ctxmenu|attached` is <= 300 ms;
  - at least 18 of the 20 cycles produce a `ctxmenu|attached` line.

Measurement: latency is read from the plugin log, whose lines start with an
ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SS.mmm|channel|event|...`, e.g.
`2026-12-01T15:22:20.261|panel|created|...`). The context-menu interceptor
attaches at panel attach, so `ctxmenu|attached` appears right after
`webhost|created` for the same cycle. Each cycle opens ONE Calc document,
activates its frame, and shows the PluginHostDeck sidebar; the previous
document is fully closed before the next one opens, so at most one panel is
alive at a time and the Nth `ctxmenu|attached` after the global mark belongs
to cycle N. Stage 8 showed a second document's panel can dispose ~250 ms
after attach when another window takes focus; strict sequential cycles avoid
that here.
"""
import json
import os
import re
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

CYCLES = 20
ATTACH_TIMEOUT = 30  # seconds per cycle
MIN_OK = 18
MEDIAN_LIMIT_MS = 300.0

_CREATED_RE = re.compile(r"\|panel\|created\|")
_ATTACH_RE = re.compile(r"\|ctxmenu\|attached")


def _parse_stamp(line):
    """Parse the leading ISO timestamp of a log line (see module docstring format)."""
    return datetime.strptime(line[:23], "%Y-%m-%dT%H:%M:%S.%f")


def _attach_lines_after(mark):
    return [l for l in harness.read_log_lines()[mark:] if _ATTACH_RE.search(l)]


def _latency_for_cycle(mark, ordinal):
    """(attach_line, latency_ms) for the `ordinal`-th ctxmenu|attached after mark.

    The latency source is the matching `panel|created` line nearest above the
    attach line (same attach cycle), both timestamped by the plugin host.
    """
    lines = harness.read_log_lines()
    attach_idx = None
    seen = 0
    for i in range(mark, len(lines)):
        if _ATTACH_RE.search(lines[i]):
            seen += 1
            if seen == ordinal:
                attach_idx = i
                break
    if attach_idx is None:
        return None, None
    for i in range(attach_idx - 1, mark - 1, -1):
        if _CREATED_RE.search(lines[i]):
            delta_ms = (_parse_stamp(lines[attach_idx]) - _parse_stamp(lines[i])).total_seconds() * 1000.0
            return lines[attach_idx], max(0.0, round(delta_ms, 1))
    return lines[attach_idx], None


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def run():
    # The log file is appended across runs; this mark ignores everything earlier.
    mark = harness.log_mark()
    office = harness.Office().start()
    latencies = [None] * CYCLES
    attach_lines = [None] * CYCLES
    try:
        for i in range(CYCLES):
            doc = None
            try:
                doc = office.new_document("calc")
                frame = doc.getCurrentController().getFrame()
                frame.activate()
                # Cycle N waits for the Nth ctxmenu|attached after the global mark.
                seen_before = len(_attach_lines_after(mark))
                harness.show_sidebar_deck(office, frame, "PluginHostDeck")
                deadline = time.time() + ATTACH_TIMEOUT
                while time.time() < deadline and len(_attach_lines_after(mark)) <= seen_before:
                    time.sleep(0.05)
                if len(_attach_lines_after(mark)) > seen_before:
                    attach_lines[i], latencies[i] = _latency_for_cycle(mark, seen_before + 1)
            finally:
                try:
                    if doc is not None:
                        doc.close(True)
                except Exception:  # noqa: BLE001 - best-effort teardown
                    pass
                time.sleep(0.5)  # let disposal settle before the next cycle
    finally:
        office.stop()

    measured = [l for l in latencies if l is not None]
    cycles_ok = len(measured)
    results = {
        "latencies_ms": latencies,
        "attach_lines": attach_lines,
        "cycles_total": CYCLES,
        "cycles_ok": cycles_ok,
        "median_ms": round(_median(measured), 1) if measured else None,
        "min_ms": min(measured) if measured else None,
        "max_ms": max(measured) if measured else None,
    }
    results["pass"] = bool(cycles_ok >= MIN_OK
                           and results["median_ms"] is not None
                           and results["median_ms"] <= MEDIAN_LIMIT_MS)

    print(json.dumps(results, indent=2))
    return results["pass"]


if __name__ == "__main__":
    result = run()
    print("stage11:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
