"""Prove a command whose undo context cannot be opened is refused before it edits anything.

`CommandEngine::run` opens one grouped Undo context (beginUndoContext) so any number of native edits
inside a command revert with one Undo, and a failing command rolls back. Before the slice-56 fix,
beginUndoContext silently continued without a context when the document's undo manager was locked; the
script then ran unguarded and a thrown error left its edits in the document with nothing to undo (the
audit reproduced "FIRST-EDIT" surviving with an empty Undo stack). The fix makes beginUndoContext report
failure and the engine refuses the command before evaluating it.

This gate is the regression for that defect. Hooks-off build. The fixture appends "-EDIT" to the first
paragraph and then throws. With the document's undo manager locked for the duration of the command:
  1. the paragraph text is UNCHANGED (the script never ran);
  2. the page receives a rejection ("CommandRejected"), not a "command|ok";
  3. the fixture's prior Undo still works and no partial edit can be redone.
When the undo manager is NOT locked the same fixture DOES run and edit, so the gate also proves the
refusal is specific to the no-context case rather than the fixture being a no-op.
The third case catches a Writer ReplaceTextSmart failure after AddText and returns normally from JS.
The native command owner must still report the failure and roll back AddText.
An empty failing command also preserves a prior edit titled like its first generated Undo context.
"""
import ctypes
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK  # noqa: E402

PLUGIN = "command-rollback-refused"
SEED_TEXT = ("FIRST", "SECOND", "THIRD")
# The engine reports a live run that threw as "command|error"; a refusal is "command|rejected".
_TERMINAL = ("|command|rejected|", "|command|ok|", "|command|error|")


def _body_paragraphs(doc):
    out = []
    for element in doc.getText().createEnumeration():
        try:
            if element.supportsService("com.sun.star.text.Paragraph"):
                out.append(element)
        except Exception:  # noqa: BLE001 - non-text block
            continue
    return out


def _seed(doc, first):
    body = doc.getText()
    cursor = body.createTextCursor()
    body.insertString(cursor, first, False)
    for text in SEED_TEXT[1:]:
        body.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        body.insertString(cursor, text, False)


def _selection_owners():
    """Query X11 directly; asking UNO for clipboard contents can dispatch office events."""
    x11 = ctypes.CDLL("libX11.so.6")
    display = ctypes.c_void_p
    atom = ctypes.c_ulong
    x11.XOpenDisplay.argtypes, x11.XOpenDisplay.restype = [ctypes.c_char_p], display
    x11.XInternAtom.argtypes, x11.XInternAtom.restype = [display, ctypes.c_char_p, ctypes.c_int], atom
    x11.XGetSelectionOwner.argtypes, x11.XGetSelectionOwner.restype = [display, atom], ctypes.c_ulong
    x11.XCloseDisplay.argtypes = [display]
    dpy = x11.XOpenDisplay(None)
    if not dpy:
        raise RuntimeError("Cannot observe X11 selections without a display")
    try:
        return {key: x11.XGetSelectionOwner(dpy, x11.XInternAtom(dpy, key.encode(), 0))
                for key in ("CLIPBOARD", "PRIMARY")}
    finally:
        x11.XCloseDisplay(dpy)


def _pre_close_state(doc, body, undo, controller, view, *, require_x11):
    caret = body.createTextCursorByRange(view.getStart())
    caret.gotoStart(True)
    state = {"body": body.getString(), "undo": tuple(undo.getAllUndoActionTitles()),
             "redo": tuple(undo.getAllRedoActionTitles()), "modified": doc.isModified(),
             "propertyDeck": controller.getSidebar().getDecks().getByName("PropertyDeck").isActive(),
             "selection": view.getString(), "selectionStart": len(caret.getString())}
    try:
        state["x11Owners"] = _selection_owners()
    except (OSError, RuntimeError):
        if require_x11:
            raise
        state["x11Owners"] = None  # Unobserved, not evidence that neither selection had an owner.
    return state


def _run_case(office, lock=False, first=SEED_TEXT[0]):
    doc = office.new_document("writer")
    observe_close = False
    try:
        _seed(doc, first)
        undo = doc.getUndoManager()
        undo.clear()
        body = doc.getText()
        seed = body.getString()
        prior_title = "Plugin command #1" if first == "COLLISION" else "prior Writer edit"
        undo.enterUndoContext(prior_title)
        body.insertString(body.getEnd(), "-PRIOR", False)
        undo.leaveUndoContext()
        before = body.getString()
        assert before == seed + "-PRIOR"
        assert tuple(undo.getAllUndoActionTitles()) == (prior_title,)
        controller = doc.getCurrentController()
        view = controller.getViewCursor()
        view.gotoStart(False)
        mark = harness.log_mark()
        if lock:
            undo.lock()
        try:
            harness.show_sidebar_deck(office, controller.getFrame(), "PluginHostDeck")
            # Either a host refusal (locked) or the fixture's own error (unlocked) must arrive.
            hits = harness.wait_for_new_log(
                mark,
                lambda x: any(tok + PLUGIN in x for tok in _TERMINAL),
                timeout=40,
            )
            assert hits, harness.read_log_lines()[mark:][-8:]
            line = hits[0]
        finally:
            if lock:
                undo.unlock()
        after = body.getString()
        titles = tuple(undo.getAllUndoActionTitles())
        assert after == before, (line, after, before)
        assert titles == (prior_title,), (line, titles)
        assert not undo.isRedoPossible(), (line, undo.getAllRedoActionTitles())
        undo.undo()
        assert body.getString() == seed and not undo.isUndoPossible(), (line, body.getString())
        undo.redo()
        assert body.getString() == before and not undo.isRedoPossible(), (line, body.getString())
        # Writer remembers the active deck. Delay the next plugin's init until its document is seeded.
        harness.show_sidebar_deck(office, controller.getFrame(), "PropertyDeck")
        observe_close = first == "COLLISION"
        return {"line": line, "body": after, "undoTitles": titles}
    finally:
        try:
            doc.setModified(False)
            if observe_close:
                state = _pre_close_state(doc, body, undo, controller, view, require_x11=False)
                print("functional COLLISION pre-close:", json.dumps(state), flush=True)
        finally:
            doc.close(True)


if __name__ == "__main__":
    try:
        assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
        assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
        with harness.checked_office(timeout=60) as office:
            locked = _run_case(office, lock=True)
        with harness.checked_office(timeout=60) as office:
            unlocked = _run_case(office, lock=False)
        with harness.checked_office(timeout=60) as office:
            collision = _run_case(office, first="COLLISION")
        with harness.checked_office(timeout=60) as office:
            caught = _run_case(office, first="CATCH")

        # 1. The locked command was refused and its edit never ran.
        assert "-EDIT" not in locked["body"], \
            f"locked command left an edit in the document: {locked['body']!r}"
        assert locked["body"].split("\n")[0] == SEED_TEXT[0], \
            f"first paragraph changed under a locked command: {locked['body']!r}"
        # 2. The page received a rejection, not a success.
        assert "|command|rejected|" in locked["line"], \
            f"locked command was not rejected: {locked['line']!r}"
        assert "|command|ok|" not in locked["line"], \
            f"locked command reported success: {locked['line']!r}"
        # Negative control: with an unlocked undo manager the same script RUNS and throws. The
        # rollback then reverts its "-EDIT", so the body is unchanged and the prior Undo survives. The
        # page seen is "command|error" rather than "command|rejected". This proves the locked refusal
        # is specific to a busy undo history and not the fixture being a no-op.
        assert "|command|error|" in unlocked["line"], \
            f"unlocked command did not run: {unlocked['line']!r}"
        assert "|command|rejected|" not in unlocked["line"], \
            f"unlocked command was wrongly refused: {unlocked['line']!r}"
        assert "-EDIT" not in unlocked["body"], \
            f"a failed unlocked command was not rolled back: {unlocked['body']!r}"
        assert "ordinary writer command failed" in unlocked["line"], unlocked["line"]
        assert "|command|error|" in collision["line"] and "ReplaceTextSmart" in collision["line"], collision
        assert "|command|error|" in caught["line"] and "ReplaceTextSmart" in caught["line"], caught

        print(json.dumps({"locked": locked, "unlocked": unlocked, "collision": collision, "caught": caught}, indent=2))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"command_rollback: FAIL: {err}")
    print("command_rollback: PASS")
