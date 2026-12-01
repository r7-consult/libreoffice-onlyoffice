#!/usr/bin/env python3
"""Drives live Calc through UNO and checks the undocked panel startup log.

Run with the selected LibreOffice's bundled Python (it imports uno):
  LO_PROGRAM=/tmp/lo25fullroot/opt/libreoffice25.2/program \
  PLUGINHOST_PROFILE_DIR=/tmp/ph-live PLUGINHOST_LOG=/tmp/ph-live.log \
  python3 tests/linux_undocked_live.py

The profile must already contain the OXT (run-calc.sh installs it, but does not open a
UNO socket). Pass = panel created, floating fallback ready, one webhost created, loaded.
Sidebar docking is not claimed: the parent is not a GtkSocket in this runtime.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

RESULT = "tests/linux_undocked_live: PASS"


def main():
    log = os.environ.get("PLUGINHOST_LOG")
    if not log:
        print("PLUGINHOST_LOG is not set", file=sys.stderr)
        return 2
    if os.path.exists(log):
        os.remove(log)
    office = harness.Office().start()
    try:
        doc = office.new_document("calc")
        frame = doc.getCurrentController().getFrame()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        # logEvent writes area|event|detail, so an event without detail has no trailing pipe.
        if not harness.wait_for_log(lambda l: "|webhost|loaded" in l, timeout=45):
            print("no webhost|loaded; see " + log, file=sys.stderr)
            return 1
        time.sleep(1)
        lines = harness.read_log_lines()
        need = ("|panel|created|", "|webhost|ready|mode=floating", "|protocol|handshake|",
                "|webhost|loaded")
        missing = [n for n in need if not any(n in l for l in lines)]
        created = sum(1 for l in lines if "|webhost|created|" in l)
        refused = [l for l in lines if "|webhost|plug-rejected|" in l]
        if missing or created != 1 or not refused:
            print(f"created={created} plug_rejected={len(refused)} missing={missing}", file=sys.stderr)
            print("\n".join(lines), file=sys.stderr)
            return 1
        doc.close(True)
    finally:
        office.stop()
    print(RESULT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
