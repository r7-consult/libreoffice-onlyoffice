"""Desktop shutdown control. Run with the selected Office Python, fresh profile, no install."""
import json
import os
import subprocess
from pathlib import Path
import time

import harness
from com.sun.star.accessibility.AccessibleStateType import FOCUSED, SHOWING, FOCUSABLE, EDITABLE
from com.sun.star.accessibility.AccessibleRole import DOCUMENT_TEXT, MENU_BAR, PANEL, PARAGRAPH
from probe_sidebar_registration import registration
from test_r7_open import profile_backend
from test_upstream_datepicker import current_document, open_document_via_ipc
from test_stage15 import system_environment
from com.sun.star.lang.SystemDependent import SYSTEM_XWINDOW


def nodes(obj, depth=0):
    c = getattr(obj, 'AccessibleContext', obj)
    yield c
    if depth < 22 and c.AccessibleRole != MENU_BAR:
        for i in range(c.AccessibleChildCount):
            child = c.getAccessibleChild(i)
            if child: yield from nodes(child, depth + 1)


def named(parent, labels):
    for i in range(parent.AccessibleChildCount):
        c = parent.getAccessibleChild(i).AccessibleContext
        if ' '.join(c.AccessibleName.split()) in labels: return c
    raise RuntimeError(f'Missing control: {labels}')


def state(c, flag):
    states = c.getAccessibleStateSet()
    return bool(states & flag) if isinstance(states, int) else states.contains(flag)


def wait(fn, label):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        value = fn()
        if value: return value
        time.sleep(.15)
    raise RuntimeError(label)


def properties(frame):
    decks = frame.Controller.Sidebar.Decks
    if not decks.ElementNames:
        menu = frame.ContainerWindow.AccessibleContext.getAccessibleChild(0).AccessibleContext
        view = named(menu, ('Вид', 'View'))
        assert named(view, ('Боковая панель', 'Sidebar')).doAccessibleAction(0)
    wait(lambda: 'PropertyDeck' in decks.ElementNames, 'Properties not available')
    deck = decks.getByName('PropertyDeck')
    deck.activate(True)
    def button():
        return next((c for c in nodes(frame.ContainerWindow) if
                     c.AccessibleName in ('Свойства (Ctrl+Alt+1)', 'Properties (Ctrl+Alt+1)')
                     and state(c, SHOWING)), None)
    return wait(button, 'Properties tab not showing')


def run():
    profile = Path(os.environ['PLUGINHOST_PROFILE_DIR'])
    assert not profile.exists(), 'Refusing to reuse a profile'
    dest = profile.parent/'control.json'
    data = dict(profile=harness.profile_arg(), display=os.environ['DISPLAY'], documents=[])
    def save(): dest.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    checked = harness.checked_office()
    try:
        with checked as office:
            provider = office.ctx.ServiceManager.createInstanceWithContext('com.sun.star.configuration.ConfigurationProvider', office.ctx)
            registry = registration(provider, 'DeckList', ('PluginHostDeck', 'PropertyDeck'))
            assert registry['PluginHostDeck'] is None and registry['PropertyDeck']['Id']=='PropertyDeck'
            data.update(registry_count=registry['count'], plugin_deck=registry['PluginHostDeck'])
            for n in range(2):
                doc = open_document_via_ipc(harness, office, 'writer')
                frame = doc.CurrentController.Frame
                data['pid'], data['vcl'] = profile_backend(harness.profile_arg())
                assert data['vcl'] == ['qt5']
                record = {'uid':doc.RuntimeUID, 'module':doc.Identifier}
                data['documents'].append(record); save()
                if n: assert record['uid'] != data['documents'][0]['uid']
                tab = properties(frame)
                record['properties_tab'] = tab.AccessibleName; save()
                if n == 0:
                    panel = next(c for c in nodes(frame.ContainerWindow) if c.AccessibleRole==PANEL and c.AccessibleName in ('Свойства','Properties'))
                    controls = list(nodes(panel))
                    focus_target = next(c for c in controls if all(state(c,f) for f in (SHOWING,EDITABLE,FOCUSABLE)))
                    focus_target.grabFocus()
                    wait(lambda: state(focus_target, FOCUSED), 'Properties input did not gain focus')
                    record['properties_focused'] = True
                    record['focused_input'] = {'name':focus_target.AccessibleName,'role':focus_target.AccessibleRole}; save()
                    body = next(c for c in nodes(frame.ContainerWindow) if c.AccessibleRole==DOCUMENT_TEXT)
                    paragraph = next(c for c in nodes(body) if c.AccessibleRole==PARAGRAPH)
                    # Writer's UNO grabFocus on an accessible paragraph does not reliably
                    # transfer keyboard focus. Click the blank first paragraph in this frame.
                    loc = paragraph.LocationOnScreen
                    size = paragraph.Size
                    assert size.Width > 0 and size.Height > 0
                    xid = frame.ContainerWindow.getWindowHandle((), SYSTEM_XWINDOW).WindowHandle
                    subprocess.run(['xdotool','windowraise',str(xid),'windowfocus','--sync',str(xid),'mousemove',
                                    str(loc.X + min(5,size.Width//2)),str(loc.Y + size.Height//2),
                                    'click','1'],check=True,env=system_environment(),timeout=5)
                    def focused_document():
                        for c in nodes(body):
                            if state(c, FOCUSED): return {'name':c.AccessibleName,'role':c.AccessibleRole}
                        if frame.ComponentWindow.hasFocus(): return {'component_window_has_focus':True}
                    record['document_focus'] = wait(focused_document, 'Writer document did not regain focus')
                    assert not state(focus_target, FOCUSED)
                menu_close = os.environ.get('TRACE_WRITER_UI_CLOSE') == '1'
                if menu_close:
                    window = frame.ContainerWindow.AccessibleContext
                    bar = next(c for c in nodes(window) if c.AccessibleRole == MENU_BAR)
                    menu = named(bar, ('Файл', 'File'))
                    close = named(menu, ('Закрыть', 'Close'))
                    record['close_menu'] = [menu.AccessibleName, close.AccessibleName]
                # Bound the close on the same monotonic clock as GDB.
                record['close_begin_ns'] = time.monotonic_ns()
                try:
                    if menu_close:
                        record['menu_returned'] = close.doAccessibleAction(0)
                        assert record['menu_returned'], 'File → Close not accepted'
                        wait(lambda: current_document(office, 'writer') is None, 'Writer document still open')
                    else:
                        doc.close(True)
                finally:
                    record['close_end_ns'] = time.monotonic_ns(); save()
                assert current_document(office, 'writer') is None
                record['closed'] = True; save()
    finally:
        if hasattr(checked,'proc'):
            data['exit_status'], data['new_dumps'] = checked.shutdown_details()
        save(); print(json.dumps(data,ensure_ascii=False),flush=True)


if __name__ == '__main__': run()
