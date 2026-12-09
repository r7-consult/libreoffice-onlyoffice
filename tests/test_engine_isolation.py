"""QuickJS realm isolation between two documents that use the same plugin.

Each plugin page gets its own browser session with a per-document session key
(``pluginId|pathToken(url)`` for a saved document, ``pluginId|unsaved-<pointer>``
for a fresh one). ``CommandEngine`` used to key its QuickJS realm by ``pluginId``
only, so the second document could read the first document's JS globals.

The fixture (tests/plugins/engine-isolation) writes, from one callCommand:
  A1 = the realm token that was there before this command ("absent" only in a fresh realm)
  B1 = this page's own token (proves this document's page actually ran)

Pass: doc1 A1 == "absent" and doc2 A1 == "absent" with distinct B1 tokens, while both
documents stay alive. That is observable document state, so it runs on a release build
(no PH_TEST_HOOKS).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "engine-isolation"




def _open_and_wait(office, doc, mark):
    frame = doc.getCurrentController().getFrame()
    frame.activate()
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    handshakes = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
    if not handshakes:
        raise RuntimeError(f"no {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}")
    return harness.wait_cell(doc, "A1"), harness.wait_cell(doc, "B1")


def run():
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG for command assertions"
    results = {}
    docs = []
    with harness.checked_office(timeout=30) as office:
        try:
            mark = harness.log_mark()
            doc1 = office.new_document("calc")
            docs.append(doc1)
            results["doc1"], results["token1"] = _open_and_wait(office, doc1, mark)

            mark2 = harness.log_mark()
            doc2 = office.new_document("calc")
            docs.append(doc2)
            results["doc2"], results["token2"] = _open_and_wait(office, doc2, mark2)

            results["distinct_pages"] = bool(results["token1"]) and results["token1"] != results["token2"]
            results["doc1_alive"] = doc1.getSheets().getCount() >= 1
            results["doc2_alive"] = doc2.getSheets().getCount() >= 1
        finally:
            for doc in reversed(docs):
                try:
                    doc.setModified(False)
                    doc.close(True)
                except Exception:  # noqa: BLE001 - best effort during teardown
                    pass

    print(json.dumps(results, indent=2))
    return bool(results.get("doc1") == "absent" and results.get("doc2") == "absent"
                and results.get("distinct_pages") and results.get("doc1_alive")
                and results.get("doc2_alive"))


if __name__ == "__main__":
    ok = run()
    print("engine-isolation:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
