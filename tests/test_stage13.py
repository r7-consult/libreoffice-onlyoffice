"""Stage 13 gate: row-2 reuse semantics on current bits.

Pass:
  - deck switch away and back on the same document appends no second
    `webhost|created|hello|` line (the session view is reused, not restarted);
  - the context-menu interceptor stays attached for the document;
  - UNO stays responsive throughout.
Scope note: closing a document parks its session by design
(src/plugin_panel.cxx:448 releases that document's browser) and a new unsaved
document gets a fresh session key (stage 8/9 per-document isolation), so the
row-2 criterion "created once" applies to same-document switches only.
Re-measures row 2 against the current tree (post R8 deferral, ENOENT fix).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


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

        def _created():
            return [l for l in harness.read_log_lines()[mark:]
                    if "|webhost|created|hello|" in l]

        deadline = time.time() + 30
        while time.time() < deadline and not _created():
            time.sleep(0.5)
        results["created_initial"] = len(_created())

        # Deck switch away and back on the same frame.
        harness.show_sidebar_deck(office, frame1, "NavigatorDeck")
        time.sleep(1)
        harness.show_sidebar_deck(office, frame1, "PluginHostDeck")
        time.sleep(1)
        results["created_after_switch"] = len(_created())
        results["no_restart_on_switch"] = results["created_after_switch"] == results["created_initial"]

        ctxmenu = [l for l in harness.read_log_lines()[mark:] if "|ctxmenu|attached" in l]
        results["ctxmenu_attached"] = bool(ctxmenu)
        results["uno_alive"] = doc1.getSheets().getCount() >= 1

        doc1.close(True)
        docs.clear()
    finally:
        for doc in reversed(docs):
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001
                pass
        office.stop()

    print(json.dumps(results, indent=2))
    return all([results.get("no_restart_on_switch"), results.get("ctxmenu_attached"),
                results.get("uno_alive")])


if __name__ == "__main__":
    result = run()
    print("stage13:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
