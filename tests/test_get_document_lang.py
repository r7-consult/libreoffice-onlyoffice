"""Gate: executeMethod("GetDocumentLang") reports the document language as a BCP-47 string.

Upstream Speech Recognition (speechrecognition/scripts/code.js:161) and AI summarization
(ai/scripts/summarization.js:114) call executeMethod("GetDocumentLang") and compare the reply
against literal option values such as "en-US"/"fr-FR". The host had no branch, so every call
threw "method not supported" and the callback received `undefined`.

The gate sets the Calc default style CharLocale to fr-FR, then asserts the fixture's reply cell
equals "lang=fr-FR" -- i.e. the host reads real document state, not a hard-coded constant.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "get-document-lang"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort during teardown
            pass


def _set_default_locale(doc, language, country):
    from com.sun.star.lang import Locale  # type: ignore
    family = doc.getStyleFamilies().getByName("CellStyles")
    style = family.getByName("Default")
    style.setPropertyValue("CharLocale", Locale(language, country, ""))


def _calc_pass(office):
    doc = office.new_document("calc")
    try:
        _set_default_locale(doc, "fr", "FR")
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        value = harness.wait_cell(doc, "A10", "lang=", timeout=45)
        report = {"A10": value}
    finally:
        _close(doc)

    if report.get("A10") != "lang=fr-FR":
        raise RuntimeError(f"GetDocumentLang failed: {json.dumps(report)}")
    return report


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"calc": _calc_pass(office)}
    print(json.dumps(results, indent=2))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"get_document_lang: FAIL: {err}")
    print("get_document_lang: PASS")
