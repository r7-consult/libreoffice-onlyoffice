"""Gate: pass-2 cursor-step walk-back uses SCALAR counts, and segment validation runs before any write.

Slice 62 fixes two defects in ``insertSegmentsAt`` (src/api_bridge.cxx):

1. **Scalar vs UTF-16 units.** Pass 2 walked back over ``inserted.getLength()``, but an
   ``XTextCursor`` counts Unicode SCALARS: a supplementary character is two UTF-16 units and ONE
   position. ``scalarLength()`` (mirroring the existing ``paragraphRangeEndpoints`` walk, MLR-68)
   is now the step count. The miscount is only observable at the start of the document, where the
   walk-back has no preceding paragraph to absorb the overshoot: Writer reports the walk as failed,
   the cursor does not move, and the per-run selections slide one position, so the bold run's
   selection swallows the tab and the italic run loses its italic. Verified in a direct-UNO probe:
   with the block as the first paragraph and old ``getLength()`` lengths ``[4,1,1]`` (total 6 for a
   5-position block) ``goLeft(6)`` returns ``False`` and the tab ends up weight 150.
2. **Validation before mutation.** ``setString("")`` and earlier text writes ran before a later
   segment's ``wrapping``/image validation, so a caught error could leave earlier edits behind.
   ``insertSegmentsAt`` now validates every segment up front.

The fixture pushes the block as the FIRST paragraph of an empty document (``Push`` appends it, so
the seed paragraph is empty). The Python gate reads every character's weight through UNO. One Undo
must restore the empty seed exactly.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PLUGIN = "insert-segment-steps"
HANDSHAKE = "|protocol|handshake|" + PLUGIN + "|"
EMOJI = "\U0001F600"
BLOCK = "A" + EMOJI + "B\tC"
BOLD = 150.0
PLAIN = 100.0


def _close(doc):
    if doc is not None:
        try:
            doc.setModified(False)
            doc.close(True)
        except Exception:  # noqa: BLE001 - best effort teardown
            pass


def _paras(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001
            continue
    return out


def _char_weights(paragraph):
    """(char, CharWeight, CharPosture) for every character of the paragraph's flat text."""
    flat = paragraph.getString()
    out = []
    cursor = paragraph.getText().createTextCursorByRange(paragraph.getStart())
    for _ in range(len(flat)):
        cursor.goRight(1, True)
        out.append((cursor.getString(), float(cursor.getPropertyValue("CharWeight"))))
        cursor.collapseToEnd()
    return out


def _italic_flags(paragraph):
    """(char, CharPosture) for every character; italic == CharPosture 2.0."""
    flat = paragraph.getString()
    out = []
    cursor = paragraph.getText().createTextCursorByRange(paragraph.getStart())
    for _ in range(len(flat)):
        cursor.goRight(1, True)
        posture = cursor.getPropertyValue("CharPosture")
        out.append((cursor.getString(), getattr(posture, "value", posture)))
        cursor.collapseToEnd()
    return out


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        # EMPTY document: Push appends the block, making it the first real paragraph and leaving
        # the seed paragraph empty. The pass-2 walk-back at the document start has no preceding
        # paragraph, which is where the surrogate-pair overshoot becomes observable.
        view = doc.getCurrentController().getViewCursor()
        view.gotoRange(doc.getText().getEnd(), False)
        doc.getUndoManager().clear()
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(mark, lambda line: HANDSHAKE in line, timeout=30)
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.time() + 45
        while time.time() < deadline:
            if len(_paras(doc)) >= 3:
                break
            time.sleep(0.25)
        time.sleep(0.3)

        paras = _paras(doc)
        # Paragraph 0 is the inserted block (InsertContent wrote at the body start); paragraph 1 is
        # the marker. There is no separate empty seed paragraph: the block replaces the empty one.
        block = paras[0] if len(paras) > 0 else None
        report = {
            "paragraphs": [p.getString() for p in paras],
            "block_text": block.getString() if block else None,
            "block_weights": _char_weights(block) if block else [],
            "block_postures": _italic_flags(block) if block else [],
            "titles": doc.getUndoManager().getAllUndoActionTitles(),
        }
        if report["titles"]:
            doc.getUndoManager().undo()
            time.sleep(0.2)
        report["after_undo"] = [p.getString() for p in _paras(doc)]
    finally:
        _close(doc)

    failures = []
    if report["block_text"] != BLOCK:
        failures.append(f"pushed block text {report['block_text']!r} != {BLOCK!r} "
                        f"(paragraphs={report['paragraphs']!r})")
    else:
        expected_w = [BOLD, BOLD, BOLD, PLAIN, PLAIN]          # A 😀 B bold; tab; C plain weight
        expected_p = ["NONE", "NONE", "NONE", "NONE", "ITALIC"]  # only "C" italic
        weights = report["block_weights"]
        postures = report["block_postures"]
        if len(weights) != len(expected_w):
            failures.append(f"expected {len(expected_w)} characters, read {len(weights)}: {weights!r}")
        else:
            for i, want in enumerate(expected_w):
                got_c, got_w = weights[i]
                if got_w != want:
                    failures.append(
                        f"char {i} ({got_c!r}) CharWeight {got_w} != {want}; pass 2 formatted "
                        f"the wrong range (all weights={weights!r})")
            for i, want in enumerate(expected_p):
                got_c, got_p = postures[i]
                if got_p != want:
                    failures.append(
                        f"char {i} ({got_c!r}) CharPosture {got_p} != {want}; italic run "
                        f"boundary wrong (all postures={postures!r})")
    if len(report["titles"]) != 1:
        failures.append(f"expected exactly one Undo action, got {report['titles']!r}")
    elif "Plugin command" not in report["titles"][0]:
        failures.append(f"Undo title {report['titles'][0]!r} is not the plugin command context")
    if report["after_undo"] != [""]:
        failures.append(f"one Undo did not restore the empty seed: {report['after_undo']!r}")
    if failures:
        raise RuntimeError("insert_segment_steps failed: %s: %s"
                           % (failures, json.dumps(report, indent=2, default=str)))
    return {"block": report["block_text"], "weights": report["block_weights"],
            "postures": report["block_postures"], "undoTitles": len(report["titles"])}


def run():
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    with harness.checked_office(timeout=60) as office:
        results = {"writer": _writer_pass(office)}
    print(json.dumps(results, indent=2, default=str))
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"insert_segment_steps: FAIL: {err}")
    print("insert_segment_steps: PASS")
