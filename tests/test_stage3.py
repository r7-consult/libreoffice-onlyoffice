"""Stage 3 gate: the plugin page survives sidebar deck switches without a restart.

Measured on LibreOffice 25.2.3.2: switching decks does not dispose the plugin panel, so the
browser is neither hidden nor reattached between switches. The observable keep-alive contract is
therefore: exactly one "webhost|created", no "webhost|destroyed", and no "panel|disposed" while
switching. ("webhost|reattached" is counted for information only; the historical reuse evidence
came from a document close/reopen path, not from a deck switch.)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    ok = False
    try:
        doc = office.new_document("writer")
        frame = doc.getCurrentController().getFrame()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        created = harness.wait_for_new_log(mark, lambda l: "|webhost|created|" in l, timeout=30)
        if not created:
            print("stage3: no webhost|created in log")
            return False

        for _ in range(20):
            harness.show_sidebar_deck(office, frame, "PropertyDeck")
            time.sleep(0.3)
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            time.sleep(0.3)

        time.sleep(3)
        lines = harness.read_log_lines()[mark:]
        n_created = sum(1 for l in lines if "|webhost|created|" in l)
        n_reattached = sum(1 for l in lines if "|webhost|reattached|" in l)
        n_destroyed = sum(1 for l in lines if "|webhost|destroyed" in l)
        n_disposed = sum(1 for l in lines if "|panel|disposed|" in l)
        print(f"stage3: created={n_created} reattached={n_reattached} destroyed={n_destroyed} disposed={n_disposed}")
        ok = n_created == 1 and n_destroyed == 0 and n_disposed == 0
        doc.close(True)
    finally:
        office.stop()
    return ok


if __name__ == "__main__":
    result = run()
    print("stage3:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
