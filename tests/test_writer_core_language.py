"""Gate: `ApiCore.SetLanguage` is a real, undoable metadata write with an honest refusal boundary.

`tests/test_writer_text_highlighter.py` proves the PINNED plugin's combined Apply (highlight + language).
This gate isolates the three MLR-70 claims that the combined gate cannot separate, using the harness
(`tests/plugins/writer-core-language`):

  1. **equal-language no-op** -- `SetLanguage("en-US")` on an en-US document must leave the metadata
     unchanged AND commit no Undo entry (measured inside command 1, then observed after it closed);
  2. **script/subtag refusal** -- `SetLanguage("zh-Hant")` throws in the shim and writes nothing (the
     document is still en-US afterwards), so a tag the host cannot represent is never truncated;
  3. **real write** -- `SetLanguage("de-DE")` in command 2 changes `XDocumentProperties.Language` and
     creates exactly ONE Undo entry; one Undo restores en-US.

An API reply is never accepted as proof: the oracle reads `XDocumentProperties.Language` through UNO
and the Undo manager's titles directly.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "writer-core-language"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _metadata_language(doc):
    loc = doc.getDocumentProperties().Language
    return (loc.Language + "-" + loc.Country) if loc.Country else loc.Language


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        doc.getText().setString("core-language seed")
        props = doc.getDocumentProperties()
        en = office.uno.createUnoStruct("com.sun.star.lang.Locale")
        en.Language, en.Country = "en", "US"
        props.Language = en
        baseline = _metadata_language(doc)

        controller = doc.getCurrentController()
        doc.getUndoManager().clear()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        # The fixture chains two commands; wait until the second has committed.
        deadline = time.monotonic() + 60
        titles = []
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:]
                      if "command|error" in line or "command|rejected" in line or "command|timeout" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            titles = doc.getUndoManager().getAllUndoActionTitles()
            if _metadata_language(doc) == "de-DE" and titles:
                break
            time.sleep(0.25)

        after_write = {
            "lang": _metadata_language(doc),
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        applied_title = doc.getUndoManager().getCurrentUndoActionTitle()
        # Undo the real change; the metadata must return to the seed.
        if after_write["titles"]:
            doc.getUndoManager().undo()
        after_undo = {"lang": _metadata_language(doc)}
    finally:
        _close(doc)

    failures = []
    if baseline != "en-US":
        failures.append(f"seed must be en-US, got {baseline!r}")
    # (3) The write landed and is the ONLY committed entry (no early/equal/refused entry survived).
    if after_write["lang"] != "de-DE":
        failures.append(f"SetLanguage('de-DE') did not write metadata: {after_write['lang']!r}")
    if len(after_write["titles"]) != 1:
        failures.append("expected exactly one committed Undo entry after the equal/refused/write "
                        f"sequence, got {after_write['titles']!r}")
    # The single committed entry must be the plugin's grouped command, proving the equal-language
    # no-op and the refused tag did NOT each leave an entry of their own.
    if after_write["titles"] and not str(applied_title).startswith("Plugin command #"):
        failures.append(f"the committed entry must be the plugin's command entry, got {applied_title!r}")
    # Undo restores the seed.
    if after_undo["lang"] != "en-US":
        failures.append(f"one Undo did not restore en-US: {after_undo['lang']!r}")

    if failures:
        raise RuntimeError("writer_core_language failed: %s: %s"
                           % (failures, json.dumps({"baseline": baseline, "after": after_write,
                                                    "afterUndo": after_undo}, indent=2, default=str)))
    return {"baseline": baseline, "after": after_write, "afterUndo": after_undo}


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"writer": _writer_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"writer_core_language: FAIL: {err}")
    print("writer_core_language: PASS")
