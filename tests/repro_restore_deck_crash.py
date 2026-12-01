"""Reproducer: open a document in a profile whose LastActiveDeck is PluginHostDeck.

Before the deferral fix, the WebKit web process aborted on the first page load and LibreOffice
showed "Unspecified Application Error"; closing the document then took soffice down.
Pass condition: log has `panel|defer`, `defer-ready|<event>`, `webhost|created`, `webhost|loaded`,
no "Unspecified Application Error" on stderr, and no new crash dump.
Set PROBE_CLOSE=1 to also close the document before terminating.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def main():
    t0 = time.time()
    office = harness.Office().start()
    print("%.1f probe connected" % (time.time() - t0), flush=True)
    doc = office.new_document(os.environ.get("PROBE_DOC", "calc"))
    print("%.1f probe opened" % (time.time() - t0), flush=True)
    time.sleep(float(os.environ.get("PROBE_SLEEP", "8")))
    print("%.1f probe waited" % (time.time() - t0), flush=True)
    if os.environ.get("PROBE_CLOSE"):
        doc.close(True)
        print("%.1f probe closed" % (time.time() - t0), flush=True)
    office.stop()
    print("%.1f probe PASS" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
