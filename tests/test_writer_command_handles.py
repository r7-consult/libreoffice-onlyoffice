"""Prove a Writer paragraph handle retained across callCommand() boundaries fails closed (slice 58).

The shim caches one QuickJS realm per session, so a paragraph handle saved in command A survives into
command B. `writerEpoch` was only advanced on a successful shim Delete() inside one command, so before
this slice a handle whose ordinal had shifted (an earlier delete, another plugin's edit, an Undo) would
silently edit whatever paragraph now sits at that ordinal. The shim now returns a private rotator that
CommandEngine calls at every command entry, so a handle from an earlier command is refused.

Seed: body paragraphs ALPHA, BRAVO, CHARLIE. Command A deletes paragraph 0 (ALPHA) and THEN saves a
handle to paragraph 1, which is CHARLIE at that moment. The page then issues executeMethod("Undo"),
restoring ALPHA so paragraph 1 is BRAVO again. Command B reuses A's handle: on the baseline build the
cached realm keeps the handle valid, so Delete() would silently remove BRAVO (a paragraph the plugin
never saw at that ordinal). With the command-boundary guard, command B must answer false to the saved
handle's Delete(), throw "stale" for its AddText and range Select(), leave the seed untouched, and still
write a fresh handle. The single observable edit is "PASSED" on BRAVO.

The gate proves through UNO:
  1. the body is ALPHA / BRAVOPASSED / CHARLIE -> the stale handle deleted NOTHING; the fresh one wrote;
  2. exactly one Undo action remains (B's marker): A's delete title was consumed by the host Undo;
  3. one more Undo restores the seed           -> ALPHA / BRAVO / CHARLIE (BRAVO never deleted);
  4. no further Undo action applies           -> the host Undo was consumed inside the plugin.
An API reply is never accepted as proof.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "writer-command-handles"
SEED_TEXT = ("ALPHA", "BRAVO", "CHARLIE")


def _body_paragraphs(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001 - non-text block such as a table
            continue
    return out


def _paragraph_texts(doc):
    return [p.getString() for p in _body_paragraphs(doc)]


def _writer_pass(office):
    doc = office.new_document("writer")
    try:
        body = doc.getText()
        text_cursor = body.createTextCursor()
        body.insertString(text_cursor, SEED_TEXT[0], False)
        for text in SEED_TEXT[1:]:
            body.insertControlCharacter(text_cursor, PARAGRAPH_BREAK, False)
            body.insertString(text_cursor, text, False)
        if len(_body_paragraphs(doc)) != 3:
            raise RuntimeError(f"seed produced {len(_body_paragraphs(doc))} paragraphs, expected 3")
        seed = _paragraph_texts(doc)
        undo = doc.getUndoManager()
        undo.clear()

        controller = doc.getCurrentController()
        frame = controller.getFrame()
        frame.activate()
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        handshake = harness.wait_for_new_log(
            mark, lambda line: f"|protocol|handshake|{PLUGIN}|" in line, timeout=30
        )
        assert handshake, f"No fresh handshake: {harness.read_log_lines()[mark:][-8:]!r}"

        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            errors = [line for line in harness.read_log_lines()[mark:]
                      if "command|error" in line or "command|rejected" in line or "command|timeout" in line]
            assert not errors, f"Plugin command failed: {errors!r}"
            if _paragraph_texts(doc) == ["ALPHA", "BRAVOPASSED", "CHARLIE"] \
                    and len(undo.getAllUndoActionTitles()) >= 1:
                break
            time.sleep(0.25)

        after = _paragraph_texts(doc)
        titles = undo.getAllUndoActionTitles()
        errors = [line for line in harness.read_log_lines()[mark:]
                  if "command|error" in line or "command|rejected" in line or "command|timeout" in line]

        # 1. The stale handle deleted nothing; the fresh handle appended the marker to BRAVO.
        assert after == ["ALPHA", "BRAVOPASSED", "CHARLIE"], \
            f"body after both commands = {after!r}, expected ['ALPHA', 'BRAVOPASSED', 'CHARLIE']"
        assert not errors, f"Unexpected command error: {errors!r}"
        # 2. A's delete title was consumed by the host Undo between commands, leaving B's marker.
        assert len(titles) == 1, f"Expected exactly one remaining Undo action, got {titles!r}"
        assert all(t.startswith("Plugin command #") for t in titles), titles
        # 3. One Undo drops the marker and restores the seed: BRAVO was never deleted by the stale handle.
        undo.undo()
        assert _paragraph_texts(doc) == list(SEED_TEXT), \
            f"one Undo gave {_paragraph_texts(doc)!r}, expected {list(SEED_TEXT)!r}"
        # 4. The host Undo between commands was consumed inside the plugin, so a second Undo is a no-op.
        assert not undo.isUndoPossible(), f"unexpected leftover Undo: {undo.getAllUndoActionTitles()!r}"
        return {"seed": seed, "after": after, "undoTitles": titles, "afterOneUndo": list(SEED_TEXT)}
    finally:
        doc.setModified(False)
        doc.close(True)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
        with harness.checked_office(timeout=60) as office:
            result = _writer_pass(office)
        print(json.dumps({"writer": result}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"writer_command_handles: FAIL: {err}")
    print("writer_command_handles: PASS")
