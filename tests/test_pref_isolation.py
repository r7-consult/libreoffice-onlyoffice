"""Per-document preference (localStorage) isolation between two documents using the same plugin.

Each plugin page is served from ``https://<pluginId>.plugin.invalid/`` and each browser session is
given its own WebKit data manager with ``base-data-directory`` = ``pluginDataDir(pluginId, docKey)``
(``src/webhost_linux.cxx:132-134``, ``src/plugin_panel.cxx:387-389``). localStorage is origin-scoped
inside that data directory, so two documents must not share a stored preference.

The fixture (tests/plugins/pref-isolation) runs one callCommand on init:
  A1 = the stored preference before this page wrote it ("absent" when the store was empty)
  B1 = this page's own token (proves this document's page actually ran)
  C1 = the store read back right after this page wrote its token (positive control)

Pass requires, per document, A1 == "absent" AND C1 == B1. The A1 check alone is vacuous if
localStorage is simply broken (every document would see "absent"); C1 == B1 proves the store is
writable and readable, so A1 == "absent" then genuinely means the *other* document's value did not
carry over. A shared store would make doc2 report doc1's token in A1, exactly like the realm-leak
negative control. This is observable document state, so it runs on a release build (no PH_TEST_HOOKS).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "pref-isolation"




def _open_and_wait(office, doc, mark):
    frame = doc.getCurrentController().getFrame()
    frame.activate()
    harness.show_sidebar_deck(office, frame, "PluginHostDeck")
    handshakes = harness.wait_for_new_log(
        mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30)
    if not handshakes:
        raise RuntimeError(f"no {PLUGIN} handshake: {harness.read_log_lines()[mark:][-12:]!r}")
    return harness.wait_cell(doc, "A1"), harness.wait_cell(doc, "B1"), harness.wait_cell(doc, "C1")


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
            results["doc1"], results["token1"], results["store1"] = _open_and_wait(office, doc1, mark)

            mark2 = harness.log_mark()
            doc2 = office.new_document("calc")
            docs.append(doc2)
            results["doc2"], results["token2"], results["store2"] = _open_and_wait(office, doc2, mark2)

            results["distinct_pages"] = bool(results["token1"]) and results["token1"] != results["token2"]
            results["store1_ok"] = bool(results["store1"]) and results["store1"] == results["token1"]
            results["store2_ok"] = bool(results["store2"]) and results["store2"] == results["token2"]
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
                and results.get("store1_ok") and results.get("store2_ok")
                and results.get("distinct_pages") and results.get("doc1_alive")
                and results.get("doc2_alive"))


if __name__ == "__main__":
    ok = run()
    print("pref-isolation:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
