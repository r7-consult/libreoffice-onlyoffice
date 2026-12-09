"""Stage 1 gate: extension installs, the sidebar panel is created, and the browser attaches.

Run with the LibreOffice python: LO_PROGRAM=<libreoffice>/program <lo>/program/python tests/test_stage1.py
Pass condition: log contains "panel|created" AND "webhost|created" for Writer AND Calc.
Creation is deferred to the document's OnNew/OnLoad event (or a bounded fallback), so the gate waits
for the browser, not just for the panel object.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def run():
    results = {}
    office = harness.Office().start()
    try:
        for kind in ("writer", "calc"):
            mark = harness.log_mark()
            doc = office.new_document(kind)
            frame = doc.getCurrentController().getFrame()
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            panel = harness.wait_for_new_log(mark, lambda l: "|panel|created|" in l, timeout=30)
            web = harness.wait_for_new_log(mark, lambda l: "|webhost|created|" in l, timeout=30)
            results[kind] = bool(panel) and bool(web)
            doc.close(True)
    finally:
        office.stop()
    return results


if __name__ == "__main__":
    res = run()
    for kind, ok in res.items():
        print(f"stage1 {kind}: {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if all(res.values()) else 1)
