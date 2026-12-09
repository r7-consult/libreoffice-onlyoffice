"""Physical Apply/Revert on a selected Writer span using the unchanged marketplace texthighlighter."""
import os
from pathlib import Path
import time

import harness
from test_stage15 import system_command
from test_upstream_datepicker import open_document_via_ipc
from test_writer_text_highlighter import _char_highlights, _char_prop_vector, _metadata_language

PLUGIN = 'texthighlighter'
BODY = 'KEEP mark and mark AFTER'
PRIOR = ' [prior edit]'
START = BODY.rindex('mark')


def span(text, start, size):
    c = text.createTextCursor()
    c.gotoStart(False)
    assert c.goRight(start, False) and c.goRight(size, True)
    return c


def snapshot(doc):
    text = doc.Text
    c = span(text, START, 4)
    loc = c.CharLocale
    return dict(body=text.String, highlight=_char_highlights(doc), shading=_char_prop_vector(doc, 'CharBackColor'),
                language=_metadata_language(doc), proofing=(loc.Language, loc.Country, loc.Variant),
                titles=list(doc.UndoManager.AllUndoActionTitles))


def click(label):
    script = Path(__file__).with_name('highlighter_click.py')
    print(system_command(os.environ.get('PLUGINHOST_ATSPI_PYTHON', '/usr/bin/python3'), '-I', str(script), label,
                         timeout=55), flush=True)


def wait_state(doc, expected, label):
    deadline = time.monotonic() + 15
    while True:
        state = snapshot(doc)
        if all(state[k] == v for k, v in expected.items()):
            print(f'{label}: {state}', flush=True)
            return state
        if time.monotonic() >= deadline:
            raise AssertionError(f'{label}: actual={state}; expected={expected}; host tail={harness.read_log_lines()[-8:]}')
        time.sleep(0.1)


def exercise(office, doc, mark):
    text, c, undo = doc.Text, doc.CurrentController, doc.UndoManager
    text.String = BODY
    locale = office.uno.createUnoStruct('com.sun.star.lang.Locale')
    locale.Language, locale.Country = 'en', 'US'
    doc.DocumentProperties.Language = locale
    locale.Language, locale.Country = 'de', 'DE'
    selected = span(text, START, 4)
    selected.CharLocale = locale
    span(text, BODY.index('mark'), 4).CharHighlight = 0x00FF00
    selected.CharHighlight = 0x00FFFF
    undo.clear()
    end = text.createTextCursor(); end.gotoEnd(False)
    text.insertString(end, PRIOR, False)
    c.Frame.activate()
    assert c.select(span(text, START, 4)) and c.ViewCursor.String == 'mark'
    original = snapshot(doc)
    print('baseline:', original, flush=True)
    assert original['body'] == BODY + PRIOR and len(original['titles']) == 1
    assert original['language'] == 'en-US' and original['proofing'] == ('de', 'DE', '')
    assert original['highlight'][START:START + 4] == [0x00FFFF] * 4
    assert original['highlight'][BODY.index('mark'):BODY.index('mark') + 4] == [0x00FF00] * 4
    assert len(original['highlight']) == len(original['body'])

    harness.show_sidebar_deck(office, c.Frame, 'PluginHostDeck')
    assert harness.wait_for_new_log(mark, lambda s: f'|protocol|handshake|{PLUGIN}|' in s, timeout=30)
    assert c.ViewCursor.String == 'mark'
    click('Apply')
    colors = original['highlight'].copy()
    colors[START:START + 4] = [0xFFFF00] * 4
    expected = dict(original, language='fr-FR', highlight=colors)
    del expected['titles']
    applied = wait_state(doc, expected, 'after physical Apply')
    assert len(applied['titles']) == 2 and applied['titles'][1:] == original['titles'], applied

    click('Revert')
    wait_state(doc, original, 'after physical Revert')
    # The prior entry still undoes precisely our text edit, not part of the highlight operation.
    undo.undo()
    assert text.String == BODY and not undo.isUndoPossible()


def run():
    assert os.environ.get('PLUGINHOST_PLUGIN') == PLUGIN and os.environ.get('PLUGINHOST_LOG')
    assert 'PLUGINHOST_TEST_MODE' not in os.environ
    with harness.checked_office() as office:
        mark = harness.log_mark()
        doc = open_document_via_ipc(harness, office, 'writer')
        try:
            exercise(office, doc, mark)
        finally:
            doc.setModified(False)
            doc.close(True)
    print('PASS physical Text Highlighter Apply/Revert; prior edit survived', flush=True)


if __name__ == '__main__':
    run()
