"""Read Calc's frame-scoped GoToCell status without dispatching a command or moving the cursor."""
from contextlib import contextmanager

import harness
import unohelper
from com.sun.star.frame import XStatusListener


class CursorStatus(unohelper.Base, XStatusListener):
    def __init__(self):
        self.events = []

    def statusChanged(self, e):
        self.events.append((e.FeatureURL.Complete, e.IsEnabled, e.Requery, e.State))

    def disposing(self, e):
        pass


def read_cursor(office, controller):
    url = office.uno.createUnoStruct('com.sun.star.util.URL')
    url.Complete = '.uno:GoToCell'
    parser = office.ctx.ServiceManager.createInstanceWithContext('com.sun.star.util.URLTransformer', office.ctx)
    ok, url = parser.parseStrict(url)
    assert ok
    dispatch = controller.Frame.queryDispatch(url, '_self', 0)
    listener = CursorStatus()
    dispatch.addStatusListener(listener, url)
    try:
        assert len(listener.events) == 1, listener.events
        feature, enabled, requery, state = listener.events[0]
        assert feature == url.Complete and enabled and not requery, listener.events
        return state
    finally:
        dispatch.removeStatusListener(listener, url)


@contextmanager
def scratch(office):
    doc = office.new_document('calc')
    try:
        yield doc
    finally:
        doc.setModified(False)
        doc.close(True)


def verify(office, controller, label, selection, cursor):
    doc = controller.Model
    sheet = controller.ActiveSheet
    expected = sheet.getCellRangeByName(selection).AbsoluteName
    assert controller.Selection.AbsoluteName == expected
    before = doc.UndoManager.AllUndoActionTitles
    status = read_cursor(office, controller)
    print(f'{label}: {expected} -> {status!r}', flush=True)
    assert status == cursor, (status, cursor)
    assert controller.Selection.AbsoluteName == expected and doc.UndoManager.AllUndoActionTitles == before


def run():
    with harness.checked_office() as office, scratch(office) as doc:
        c = doc.CurrentController
        doc.Sheets.insertNewByName('Second sheet', 1)
        sheet = doc.Sheets.getByName('Second sheet')
        c.setActiveSheet(sheet)
        for start, direction in [('B2', '.uno:GoRightSel'), ('C2', '.uno:GoLeftSel')]:
            assert c.select(sheet.getCellRangeByName(start))
            harness.dispatch(office, c.Frame, direction)
            verify(office, c, direction, 'B2:C2', f'${start[0]}$2')
        with scratch(office) as front:
            other = front.CurrentController
            assert other.select(other.ActiveSheet.getCellRangeByName('F8'))
            office.desktop.setActiveFrame(other.Frame)
            assert office.desktop.CurrentComponent == front
            verify(office, c, 'background document', 'B2:C2', '$C$2')
            verify(office, other, 'front document', 'F8', '$F$8')
            assert office.desktop.CurrentComponent == front
        assert c.select(sheet.getCellRangeByName('B2:C2'))
        verify(office, c, 'direct rectangular selection', 'B2:C2', '$B$2')
    print('calc_cursor_status: PASS', flush=True)


if __name__ == '__main__':
    run()
