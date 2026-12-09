"""Stage 8 gate (draft): two-document session isolation.

Pass:
  - opening the plugin on two separate Calc documents creates two distinct
    webhost sessions (different docToken in each `webhost|created|hello|` line);
  - neither token is empty or the placeholder "untitled".
Each new document gets its own session key (`pluginId|unsaved-<pointer>`),
so the two tokens must differ. The `count=N` in the log is a per-session
create counter, so both sessions report count=1; it is not a global counter.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def _created_line(lines):
    """The last `webhost|created|hello|` line, as (docToken, count) or None."""
    for line in reversed(lines):
        m = re.search(r"\|webhost\|created\|hello\|([^|]+)\|count=(\d+)", line)
        if m:
            return m.group(1), int(m.group(2))
    return None


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    results = {}
    docs = []
    try:
        doc1 = office.new_document("calc")
        docs.append(doc1)
        frame1 = doc1.getCurrentController().getFrame()
        frame1.activate()
        harness.show_sidebar_deck(office, frame1, "PluginHostDeck")
        hit1 = harness.wait_for_new_log(mark, lambda l: "|webhost|created|hello|" in l, timeout=30)
        if not hit1:
            raise RuntimeError("no webhost|created|hello| log line for doc1")
        token1, count1 = _created_line(hit1)

        doc2 = office.new_document("calc")
        docs.append(doc2)
        frame2 = doc2.getCurrentController().getFrame()
        frame2.activate()
        harness.show_sidebar_deck(office, frame2, "PluginHostDeck")
        # Require a genuinely new creation: a second `created` line after the mark.
        def _created_lines_after_mark():
            return [l for l in harness.read_log_lines()[mark:]
                    if "|webhost|created|hello|" in l]
        deadline = time.time() + 30
        while time.time() < deadline and len(_created_lines_after_mark()) < 2:
            time.sleep(0.5)
        hit2 = _created_lines_after_mark()
        if not hit2:
            raise RuntimeError("no second webhost|created|hello| log line for doc2")
        token2, count2 = _created_line(hit2)

        results["docToken1"] = token1
        results["docToken2"] = token2
        results["count1"] = count1
        results["count2"] = count2
        results["isolated"] = (token1 != token2
                               and token1 not in ("", "untitled") and token2 not in ("", "untitled"))
        results["separate_sessions"] = count1 >= 1 and count2 >= 1
        results["doc1_alive"] = doc1.getSheets().getCount() >= 1
    finally:
        for doc in reversed(docs):
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()

    print(json.dumps(results, indent=2))
    return all([results.get("isolated"), results.get("separate_sessions"), results.get("doc1_alive")])


if __name__ == "__main__":
    result = run()
    print("stage8:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
