"""Read the selected suite's live UNO registry and frame. No sidebar dispatch or installation.

Run with the suite's Python, the existing isolated profile in PLUGINHOST_PROFILE_DIR,
and the editor (writer/impress) and destination JSON as arguments.
"""
import json
from pathlib import Path
import sys
import time

import unohelper
from com.sun.star.beans import PropertyValue
from com.sun.star.ui import XContextChangeEventListener

import harness
from test_r7_open import profile_backend
from test_upstream_datepicker import open_document_via_ipc


class ContextLog(unohelper.Base, XContextChangeEventListener):
    def __init__(self):
        self.events = []

    def notifyContextChangeEvent(self, event):
        self.events.append([event.ApplicationName, event.ContextName])

    def disposing(self, event):
        pass


def registration(provider, group, names):
    path = '/org.openoffice.Office.UI.Sidebar/Content/' + group
    prop = PropertyValue(Name='nodepath', Value=path)
    access = provider.createInstanceWithArguments('com.sun.star.configuration.ConfigurationAccess', (prop,))
    result = {'path': path, 'count': len(access.ElementNames)}
    for name in names:
        if not access.hasByName(name):
            result[name] = None
            continue
        node = access.getByName(name)
        result[name] = {key: node.getPropertyValue(key) for key in
                        ('Id', 'DeckId', 'ImplementationURL', 'ContextList') if key in node.ElementNames}
    return result


def main(editor, destination):
    result = {'profile': harness.profile_arg(), 'editor': editor}
    try:
        with harness.checked_office() as office:
            service = lambda name: office.ctx.ServiceManager.createInstanceWithContext(name, office.ctx)
            provider = service('com.sun.star.configuration.ConfigurationProvider')
            result['decks'] = registration(provider, 'DeckList', ('PluginHostDeck', 'PropertyDeck'))
            result['panels'] = registration(provider, 'PanelList', ('PluginHostPanel', 'TextPropertyPanel'))
            doc = (open_document_via_ipc(harness, office, editor) if editor == 'writer' else
                   office.desktop.loadComponentFromURL('private:factory/simpress', '_blank', 0, ()))
            try:
                controller = doc.CurrentController
                frame = controller.Frame
                result['pid'], result['vcl'] = profile_backend(harness.profile_arg())
                result['active_frame'] = frame == office.desktop.CurrentFrame
                result['module'] = service('com.sun.star.frame.ModuleManager').identify(frame)
                result['frame_decks'] = list(controller.Sidebar.Decks.ElementNames)
                mux = office.ctx.getValueByName('/singletons/com.sun.star.ui.ContextChangeEventMultiplexer')
                listener = ContextLog()
                mux.addContextChangeEventListener(listener, controller)
                try:
                    end = time.monotonic() + 3
                    while not listener.events and time.monotonic() < end:
                        time.sleep(.1)
                    result['context_events'] = list(listener.events)
                finally:
                    mux.removeContextChangeEventListener(listener, controller)
            finally:
                doc.close(True)
        result['clean_exit'] = True
    finally:
        Path(destination).write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main(*sys.argv[1:])
