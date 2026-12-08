"""Item 102: compare Writer close on two OXTs, not the functional collision verdict.

The original same-title case loses -PRIOR only on the baseline, so it cannot produce
matched pre-close states. Use the same COLLISION plugin branch and a noncolliding prior
title on *both* OXTs. Exercise real Undo/Redo, activate PropertyDeck, clear the modified
flag and record the state before close. Run each on fresh private Xvfb with no clipboard
owners; the clipboard state at the historical SIGSEGV was not recorded.
"""
import json
import os
import sys

import harness
from test_command_rollback import PLUGIN, _pre_close_state, _seed, _TERMINAL


def _matched_close(office):
    doc = office.new_document("writer")
    try:
        _seed(doc, "COLLISION")
        body = doc.getText()
        seed = body.getString()
        undo = doc.getUndoManager()
        undo.clear()
        prior = "prior Writer edit"
        undo.enterUndoContext(prior)
        body.insertString(body.getEnd(), "-PRIOR", False)
        undo.leaveUndoContext()
        controller = doc.getCurrentController()
        frame = controller.getFrame()
        view = controller.getViewCursor()
        view.gotoStart(False)
        mark = harness.log_mark()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        hits = harness.wait_for_new_log(mark, lambda x: any(t + PLUGIN in x for t in _TERMINAL), timeout=40)
        assert hits, harness.read_log_lines()[mark:][-8:]
        line = hits[0]
        assert "|command|error|" in line and "ReplaceTextSmart needs a non-empty selection" in line, line
        assert body.getString() == seed + "-PRIOR", body.getString()
        assert tuple(undo.getAllUndoActionTitles()) == (prior,) and not undo.isRedoPossible()
        undo.undo()
        assert body.getString() == seed and not undo.isUndoPossible()
        undo.redo()
        harness.show_sidebar_deck(office, frame, "PropertyDeck")
        doc.setModified(False)
        state = _pre_close_state(doc, body, undo, controller, view, require_x11=True)
        print("pre-close:", json.dumps(state), flush=True)
        assert state["body"] == seed + "-PRIOR" and state["undo"] == (prior,) and not state["redo"], state
        assert state["propertyDeck"] and not state["modified"], state
        assert (state["selectionStart"], state["selection"]) == (len(seed), "-PRIOR"), state
        assert not any(state["x11Owners"].values()), state
    except BaseException:
        doc.setModified(False)
        raise
    finally:
        doc.close(True)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        with harness.checked_office(timeout=60) as office:
            _matched_close(office)
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"command_rollback_matched_close: FAIL: {err}")
    print("command_rollback_matched_close: PASS")
