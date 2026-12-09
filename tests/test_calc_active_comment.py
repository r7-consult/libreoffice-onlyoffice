"""Live Calc note prerequisite. Run with the selected office's pyuno Python
and a private harness profile, display, and UNO port.
"""
from contextlib import contextmanager

import harness


NOTE_TEXT = "Native active-cell note"
NOTE_AUTHOR = "Task 19 author"


def annotations(sheet):
    notes = sheet.getAnnotations()
    result = {}
    for index in range(notes.getCount()):
        note = notes.getByIndex(index)
        position = note.getPosition()
        result[(position.Column, position.Row)] = (note.getString(), note.getAuthor())
    return result


def insert_annotation(office, frame, author=NOTE_AUTHOR):
    helper = office.ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.frame.DispatchHelper", office.ctx)
    properties = [("Text", NOTE_TEXT), ("OnMainThread", True)]
    if author is not None:
        properties.append(("Author", author))
    args = []
    for name, value in properties:
        prop = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name = name
        prop.Value = value
        args.append(prop)
    helper.executeDispatch(frame, ".uno:InsertAnnotation", "", 0, tuple(args))


def select_pair(office, controller, frame, target, extend_selection):
    selected = controller.select(target)
    assert selected, "Could not select the starting cell"
    harness.dispatch(office, frame, extend_selection)
    selection = controller.getSelection().getRangeAddress()
    bounds = (selection.Sheet, selection.StartColumn, selection.StartRow,
              selection.EndColumn, selection.EndRow)
    assert bounds == (target.getCellAddress().Sheet, 2, 3, 3, 3), bounds


def check_case(office, doc, target_name, neighbor_name, extend_selection):
    controller = doc.getCurrentController()
    frame = controller.getFrame()
    frame.activate()
    sheet = controller.getActiveSheet()
    target = sheet.getCellRangeByName(target_name)
    neighbor = sheet.getCellRangeByName(neighbor_name)
    neighbor.setString(f"{neighbor_name} cell contents")
    target_position = target.getCellAddress()
    neighbor_position = neighbor.getCellAddress()
    sheet.getAnnotations().insertNew(neighbor_position, "Existing neighboring note")
    before_notes = annotations(sheet)
    neighbor_key = (neighbor_position.Column, neighbor_position.Row)
    assert set(before_notes) == {neighbor_key}, before_notes
    assert before_notes[neighbor_key][0] == "Existing neighboring note", before_notes
    before_cells = (target.getFormula(), neighbor.getFormula())
    assert before_cells == ("", f"{neighbor_name} cell contents"), before_cells

    undo = doc.getUndoManager()
    select_pair(office, controller, frame, target, extend_selection)
    # VBA reads the cursor independently of the selection's bounding rectangle.
    active = doc.createInstance("ooo.vba.VBAGlobals").ActiveCell
    active_position = (active.Column, active.Row)
    expected_active = (target_position.Column + 1, target_position.Row + 1)
    assert active_position == expected_active, (target_name, active_position)
    undo.clear()

    insert_annotation(office, frame)
    expected_notes = dict(before_notes)
    expected_notes[(target_position.Column, target_position.Row)] = (NOTE_TEXT, NOTE_AUTHOR)
    after_notes = annotations(sheet)
    assert after_notes == expected_notes, (target_name, after_notes, expected_notes)
    assert (target.getFormula(), neighbor.getFormula()) == before_cells, target_name
    titles = undo.getAllUndoActionTitles()
    assert len(titles) == 1, (target_name, titles)

    undo.undo()
    after_undo = annotations(sheet)
    assert after_undo == before_notes, (target_name, after_undo, before_notes)
    assert (target.getFormula(), neighbor.getFormula()) == before_cells, target_name
    assert not undo.isUndoPossible(), target_name
    print(f"{target_name} active in C4:D4: authored note and one Undo PASS")


@contextmanager
def scratch_calc(office):
    doc = office.new_document("calc")
    try:
        yield doc
    finally:
        doc.setModified(False)
        doc.close(True)


def check_inactive_frame(office):
    with scratch_calc(office) as doc1:
        controller1 = doc1.getCurrentController()
        frame1 = controller1.getFrame()
        frame1.activate()
        sheet1 = controller1.getActiveSheet()
        target = sheet1.getCellRangeByName("D4")
        select_pair(office, controller1, frame1, target, ".uno:GoLeftSel")
        undo1 = doc1.getUndoManager()
        undo1.clear()

        with scratch_calc(office) as doc2:
            controller2 = doc2.getCurrentController()
            frame2 = controller2.getFrame()
            sheet2 = controller2.getActiveSheet()
            front_cell = sheet2.getCellRangeByName("F8")
            front_cell.setString("Front document contents")
            selected = controller2.select(front_cell)
            assert selected, "Could not select F8 in the front document"
            undo2 = doc2.getUndoManager()
            undo2.clear()
            office.desktop.setActiveFrame(frame2)
            assert office.desktop.getCurrentComponent() == doc2, "Doc2 is not frontmost"
            insert_annotation(office, frame1, author=None)

            note_texts = {position: note[0] for position, note in annotations(sheet1).items()}
            assert note_texts == {(3, 3): NOTE_TEXT}, note_texts
            assert target.getFormula() == ""
            assert annotations(sheet2) == {}
            assert front_cell.getFormula() == "Front document contents"
            assert not undo2.isUndoPossible()

            titles = undo1.getAllUndoActionTitles()
            assert len(titles) == 1, titles
            undo1.undo()
            assert annotations(sheet1) == {}
            assert target.getFormula() == ""
            assert not undo1.isUndoPossible()
            assert annotations(sheet2) == {}
            assert front_cell.getFormula() == "Front document contents"
            assert not undo2.isUndoPossible()
    print("Inactive D4 frame: note without explicit author and one Undo PASS")


def run():
    office = harness.Office()
    try:
        office.start()
        for case in (("D4", "C4", ".uno:GoLeftSel"), ("C4", "D4", ".uno:GoRightSel")):
            with scratch_calc(office) as doc:
                check_case(office, doc, *case)
        check_inactive_frame(office)
    finally:
        office.stop()


if __name__ == "__main__":
    run()
