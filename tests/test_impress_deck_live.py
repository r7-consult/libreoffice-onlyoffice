"""Open a one-slide presentation over normal IPC and verify the actual LizardTypst panel UI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def visible_controls():
    import pyatspi as at

    def visit(node, in_page=False):
        role = node.getRoleName()
        if role in ('frame', 'dialog') and node.name != 'Plugin Host':
            return
        if role == 'document web':
            uri = node.queryDocument().getAttributeValue('URI')
            if uri != 'pluginhost://lizardtypst.plugin.invalid/index.html':
                return
            in_page = True
        if in_page and node.getState().contains(at.STATE_SHOWING):
            try: text = node.queryText().getText(0, 180)
            except NotImplementedError: text = ''
            yield [role, node.name, text]
        for i in range(node.childCount):
            yield from visit(node[i], in_page)

    deadline = time.monotonic() + 8
    while True:
        controls = list(visit(at.Registry.getDesktop(0)))
        if any('Typst Code:' in row for row in controls) or time.monotonic() >= deadline:
            print(json.dumps(controls, ensure_ascii=False))
            return
        time.sleep(.15)


def run():
    import harness
    from test_stage15 import system_command

    out = Path(os.environ['PLUGINHOST_PROFILE_DIR']).parent
    insert = os.environ.get('LIZARDTYPST_INSERT') == '1'
    path = out / 'one-slide.fodp'
    path.write_text('''<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" office:version="1.2"
 office:mimetype="application/vnd.oasis.opendocument.presentation"><office:body>
 <office:presentation><draw:page draw:name="Panel check"/></office:presentation></office:body></office:document>''')
    if insert:
        path.write_text(path.read_text().replace('draw:name="Panel check"/>', '''draw:name="Panel check">
 <draw:rect draw:name="Reference" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 svg:x="1cm" svg:y="2cm" svg:width="3cm" svg:height="1cm"/></draw:page>'''))
    with harness.checked_office() as office:
        mark = harness.log_mark()
        subprocess.run([harness._soffice_executable(), '--norestore', '--nologo', '--nodefault',
                        harness.profile_arg(), path.as_uri()], check=True, timeout=15)
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            doc = office.desktop.getCurrentComponent()
            if doc and doc.supportsService('com.sun.star.presentation.PresentationDocument') and doc.URL == path.as_uri():
                break
            time.sleep(.2)
        else: raise AssertionError(f'Impress did not open {path.as_uri()}: {doc!s}')
        try:
            assert doc.DrawPages.Count == 1
            ctrl = doc.CurrentController
            decks = ctrl.getSidebar().getDecks()
            names = list(decks.getElementNames())
            print('Impress decks:', names, flush=True)
            (out / 'decks.json').write_text(json.dumps(names, indent=2))
            assert 'PluginHostDeck' in names, 'PluginHostDeck absent; stopping before dispatch'
            deck = decks.getByName('PluginHostDeck')
            deck.activate(True)
            assert harness.wait_for_new_log(mark, lambda s: '|protocol|handshake|lizardtypst|' in s)
            panels = list(deck.getPanels().getElementNames())
            assert deck.isActive() and 'PluginHostPanel' in panels
            ui = json.loads(system_command('/usr/bin/python3', '-I', str(Path(__file__).resolve()), '--ui', timeout=12))
            (out / 'controls.json').write_text(json.dumps(ui, ensure_ascii=False, indent=2))
            assert any('Typst Code:' in row for row in ui), 'plugin label not visible'
            assert doc.DrawPages.Count == 1 and not doc.isModified()
            print('PASS: active PluginHostDeck, panels:', panels, '; LizardTypst visible; one unchanged slide')
            if insert:
                check_insert(doc, out)
        finally:
            doc.close(True)


def check_insert(doc, out):
    from test_stage15 import system_command

    def snapshot(label):
        page = doc.CurrentController.CurrentPage
        shapes = [dict(type=s.ShapeType, name=s.Name, x=s.Position.X, y=s.Position.Y,
                       width=s.Size.Width, height=s.Size.Height) for s in page]
        state = dict(page=page.Name, shapes=shapes, undo=list(doc.UndoManager.AllUndoActionTitles))
        (out / (label + '.json')).write_text(json.dumps(state, indent=2))
        return state

    before = snapshot('before')
    assert len(before['shapes']) == 1 and before['shapes'][0]['name'] == 'Reference'
    print(system_command('/usr/bin/python3', '-I', str(Path(__file__).with_name('lizardtypst_insert_ui.py')),
                         str(out), timeout=80), flush=True)
    if os.environ.get('LIZARDTYPST_TRACE_INIT'):
        return
    deadline = time.monotonic() + 5
    while doc.CurrentController.CurrentPage.Count == 1 and time.monotonic() < deadline:
        time.sleep(.15)
    after = snapshot('after')
    assert len(after['shapes']) == 2, 'Insert did not add a slide object; see preview.json and after.json'
    assert before['shapes'][0] in after['shapes'] and after['undo'][1:] == before['undo'] and after['undo']
    preview = json.loads((out / 'preview.json').read_text())
    assert preview['svg'] and preview['inputHandler'] == 'function' and not preview['error']
    image, = [s for s in doc.CurrentController.CurrentPage if s.ShapeType == 'com.sun.star.drawing.GraphicObjectShape']
    assert image.Graphic is not None and image.Graphic.Type != 0
    doc.UndoManager.undo()
    assert snapshot('undo') == before
    doc.UndoManager.redo()
    assert snapshot('redo') == after
    doc.UndoManager.undo()
    assert snapshot('undo-again') == before
    print('PASS: inserted graphic; reference shape intact; one Undo restored the slide')


if __name__ == '__main__':
    if '--ui' in sys.argv: visible_controls()
    else: run()
