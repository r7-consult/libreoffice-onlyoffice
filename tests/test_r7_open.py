"""Open installed R7 plugins in blank documents; no plugin commands or document edits."""
import csv
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from office_paths import office_paths


def profile_backend(profile_arg):
    matches = []
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if (proc/'comm').read_text().strip() not in ('aoffice.bin', 'soffice.bin'):
                continue
            if profile_arg.encode() in (proc/'cmdline').read_bytes().split(b'\0'):
                libs = re.findall(r'/libvclplug_([^/\s]+)lo\.so\b', (proc/'maps').read_text())
                matches.append((int(proc.name), sorted(set(libs))))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    if len(matches) != 1:
        raise RuntimeError(f'Expected one office for {profile_arg}, found {matches}')
    return matches[0]


def visible_hosts(pid):
    from test_stage15 import system_environment
    found = subprocess.run(['xdotool','search','--all','--onlyvisible','--pid',str(pid),'--name','^Plugin Host$'],
                           capture_output=True, text=True, env=system_environment())
    if found.returncode not in (0, 1): raise RuntimeError(found.stderr)
    return found.stdout.splitlines()


def check_focus(doc, window):
    from test_stage15 import system_environment
    from com.sun.star.lang.SystemDependent import SYSTEM_XWINDOW
    frame = doc.CurrentController.Frame
    writer = str(frame.ContainerWindow.getWindowHandle((), SYSTEM_XWINDOW).WindowHandle)
    for wid in (window, writer):
        subprocess.run(['xdotool','windowfocus','--sync',wid], env=system_environment(),
                       check=True, timeout=5)
        focused = subprocess.check_output(['xdotool','getwindowfocus','-f'],
                                          env=system_environment(),text=True).strip()
        if focused != wid: raise RuntimeError(f'Focus: expected {wid}, got {focused}')


def activate_host(office, frame, attempt):
    import harness
    if os.environ.get('LO_PRODUCT') != 'AlterOffice':
        harness.show_sidebar_deck(office, frame)
        return

    decks = frame.Controller.Sidebar.Decks
    attempt['decks_before'] = list(decks.ElementNames)
    if not attempt['decks_before']:
        # Toggle the real menu item once. Direct .uno:Sidebar dispatch crashed on this suite.
        def child(parent, labels):
            for i in range(parent.AccessibleChildCount):
                candidate = parent.getAccessibleChild(i).AccessibleContext
                if ' '.join(candidate.AccessibleName.split()) in labels:
                    return candidate
            raise RuntimeError(f'Menu item not found: {labels}')
        menus = frame.ContainerWindow.AccessibleContext.getAccessibleChild(0).AccessibleContext
        view = child(menus, ('Вид', 'View'))
        item = child(view, ('Боковая панель', 'Sidebar'))
        attempt['sidebar_control'] = ' '.join(item.AccessibleName.split())
        if not item.doAccessibleAction(0): raise RuntimeError('View → Sidebar action failed')
        end = time.monotonic() + 10
        while not decks.ElementNames and time.monotonic() < end:
            time.sleep(.2)
    attempt['decks_after'] = list(decks.ElementNames)
    if 'PluginHostDeck' not in attempt['decks_after']:
        raise RuntimeError(f'PluginHostDeck unavailable: {attempt}')
    decks.getByName('PluginHostDeck').activate(True)


def close_from_file_menu(office, doc, result, receipt):
    from probe_writer_properties_cycle import named, wait
    frame = doc.CurrentController.Frame
    bar = frame.ContainerWindow.AccessibleContext.getAccessibleChild(0).AccessibleContext
    menu = named(bar, ('Файл', 'File'))
    item = named(menu, ('Закрыть', 'Close'))
    uid = doc.RuntimeUID
    entry = dict(uid=uid, menu=menu.AccessibleName, command=item.AccessibleName)
    result.setdefault('file_closes', []).append(entry)
    entry['returned'] = item.doAccessibleAction(0)
    receipt.write_text(json.dumps(result)+'\n')
    if not entry['returned']: raise RuntimeError('File → Close not accepted')
    def gone():
        models = office.desktop.Components.createEnumeration()
        while models.hasMoreElements():
            if getattr(models.nextElement(), 'RuntimeUID', None) == uid: return False
        return True
    wait(gone, f'Document {uid} remained after File → Close')
    entry['closed'] = True
    receipt.write_text(json.dumps(result)+'\n')


def open_one(editor):
    import harness
    from test_upstream_datepicker import open_document_via_ipc
    plugin = os.environ['PLUGINHOST_PLUGIN']
    with harness.checked_office() as office:
        if editor == 'impress' and os.environ.get('LO_PRODUCT') == 'AlterOffice':
            slide = Path(os.environ['PLUGINHOST_PROFILE_DIR']).parent/'control.fodp'
            slide.write_bytes(Path(__file__).with_name('blank.fodp').read_bytes())
            doc = open_document_via_ipc(harness, office, editor, slide)
            assert doc.URL == slide.as_uri()
        elif editor == 'impress':
            doc = office.desktop.loadComponentFromURL('private:factory/simpress', '_blank', 0, ())
        else:
            doc = open_document_via_ipc(harness, office, editor)
        try:
            pid, actual = profile_backend(harness.profile_arg())
            requested = os.environ.get('SAL_USE_VCLPLUGIN')
            receipt = Path(os.environ['PLUGINHOST_LOG']).with_name('open.json')
            result = dict(pid=pid, profile=harness.profile_arg(), vcl=actual, requested_vcl=requested)
            receipt.write_text(json.dumps(result)+'\n')
            if len(actual) != 1 or (requested and actual != [requested]):
                raise RuntimeError(f'Expected VCL {requested or "module"}, found {actual}')
            frame = doc.CurrentController.Frame
            result['sidebar'] = {}
            try:
                activate_host(office, frame, result['sidebar'])
            finally:
                receipt.write_text(json.dumps(result)+'\n')
            start = time.monotonic()
            observe = int(os.environ.get('R7_OPEN_SECONDS', '15'))
            if not 1 <= observe <= 45:
                raise ValueError('R7_OPEN_SECONDS must be between 1 and 45')
            end = start + observe
            while True:
                lines = harness.read_log_lines()
                seen = lambda text: any(text in line for line in lines)
                created = seen('|webhost|created|' + plugin + '|')
                loaded = seen('|webhost|loaded')
                handshake = seen('|protocol|handshake|' + plugin + '|')
                if (created and loaded and handshake) or time.monotonic() >= end:
                    break
                time.sleep(.2)
            status = 'opened' if created and loaded and handshake else 'incomplete'
            windows = visible_hosts(pid)
            result.update(status=status, windows=windows,
                          created=created, loaded=loaded, handshake=handshake,
                          observed_seconds=round(time.monotonic()-start, 2))
            if seen('|webhost|failure-page|'):
                result.update(status='failure-page', load_errors=[line.strip() for line in lines
                              if '|webhost|load-failed|' in line])
            if not windows and result['status'] in ('opened', 'failure-page'):
                result.update(status='window-not-visible')
            receipt.write_text(json.dumps(result)+'\n')
            if '--cycle' in sys.argv and result['status']=='opened':
                check_focus(doc, windows[0])
                result['focus_returned'] = True
                receipt.write_text(json.dumps(result)+'\n')
                # Close the owning document, confirm its host disappears, then open a fresh session.
                if os.environ.get('TRACE_WRITER_UI_CLOSE') == '1':
                    close_from_file_menu(office, doc, result, receipt)
                else:
                    doc.close(True)
                doc = None
                end = time.monotonic() + 8
                while visible_hosts(pid):
                    if time.monotonic() >= end: raise RuntimeError('Window remained after closing document')
                    time.sleep(.2)
                mark = harness.log_mark()
                doc = open_document_via_ipc(harness, office, editor)
                result['reopen_sidebar'] = {}
                try:
                    activate_host(office, doc.CurrentController.Frame, result['reopen_sidebar'])
                finally:
                    receipt.write_text(json.dumps(result)+'\n')
                for signal in ('|protocol|handshake|' + plugin + '|', '|webhost|loaded'):
                    if not harness.wait_for_new_log(mark, lambda line: signal in line, timeout=10):
                        raise RuntimeError(f'Reopened document missing {signal}')
                if not visible_hosts(pid): raise RuntimeError('Reopened window not mapped')
                result.update(focus_and_document_reopen=True)
                receipt.write_text(json.dumps(result)+'\n')
        finally:
            if doc is not None:
                doc.setModified(False)
                if os.environ.get('TRACE_WRITER_UI_CLOSE') == '1':
                    close_from_file_menu(office, doc, result, receipt)
                else:
                    doc.close(True)


def batch(ids):
    desktop = '--desktop' in ids
    ids = [arg for arg in ids if arg != '--desktop']
    if desktop and not os.environ.get('DISPLAY'): raise SystemExit('--desktop requires DISPLAY')
    smoke = ids == ['--smoke']
    if smoke: ids = ['hello-world','slider-diagram']
    paths = office_paths(os.environ)
    program = Path(paths['LO_PROGRAM'])
    oxt = Path(os.environ['PH_OXT']).resolve()
    with (ROOT/'docs/r7-catalog.tsv').open() as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    missing = set(ids) - {r['id'] for r in rows}
    if missing: raise SystemExit('Unknown plugin: ' + ', '.join(sorted(missing)))
    runs = ROOT/'build/r7-runs'; runs.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='open-only.', dir=runs))
    print('Receipt:', out, flush=True)
    setup = dict(oxt=str(oxt), sha256=hashlib.sha256(oxt.read_bytes()).hexdigest(),
                 display=os.environ['DISPLAY'] if desktop else 'Xvfb', **paths)
    (out/'setup.json').write_text(json.dumps(setup,indent=2)+'\n')
    setup['office'] = subprocess.check_output([paths['LO_EXECUTABLE'],'--version'],text=True).strip()
    (out/'setup.json').write_text(json.dumps(setup,indent=2)+'\n')

    def check(item):
        index, row = item
        key = row['id']; editors = row['editors'].split(',')
        editor = next(e for tag,e in [('word','writer'),('cell','calc'),('slide','impress')] if tag in editors)
        folder = out/key; folder.mkdir()
        profile = folder/'profile'
        env = dict(os.environ)
        env.update(paths, PLUGINHOST_PLUGIN=key, PLUGINHOST_PROFILE_DIR=str(profile),
                   PLUGINHOST_DATA_DIR=str(folder/'data'), PLUGINHOST_LOG=str(folder/'host.log'),
                   PLUGINHOST_PORT=str(int(os.environ.get('R7_PORT_BASE','49100'))+index),
                   GDK_BACKEND='x11')
        if not desktop:
            runtime = folder/'runtime'; runtime.mkdir(mode=0o700)
            env.update(XDG_RUNTIME_DIR=str(runtime), LC_ALL='C.UTF-8')
            env.pop('AT_SPI_BUS_ADDRESS',None)
        if paths['LO_PRODUCT'] == 'LibreOffice': env.setdefault('SAL_USE_VCLPLUGIN','gtk3')
        env.pop('PLUGINHOST_TEST_MODE',None)
        with (folder/'office.log').open('w') as log:
            try:
                subprocess.run([ROOT/'scripts/install-linux.sh','--profile',profile,'--oxt',oxt],
                               stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=60)
                # The suite's Python loads pyuno and native modules from its own distribution.
                pyenv = dict(env, LD_LIBRARY_PATH=os.pathsep.join(filter(None,(paths['LO_LIB_DIR'],env.get('LD_LIBRARY_PATH')))))
                args = ['--cycle'] if smoke and key=='hello-world' else []
                display_args = [] if desktop else ['dbus-run-session','--','xvfb-run','-a']
                subprocess.run([*display_args,program/'python',__file__,'--open',editor,*args],
                               stdout=log,stderr=subprocess.STDOUT,env=pyenv,check=True,timeout=100)
                result=json.loads((folder/'open.json').read_text())
                result['clean_shutdown'] = True
            except (subprocess.SubprocessError,OSError) as exc:
                result = json.loads((folder/'open.json').read_text()) if (folder/'open.json').exists() else {}
                result.update(status='run-error',error=str(exc))
        return dict(plugin=key,editor=editor,revision=row['commit'],**result)

    selected=[(i,r) for i,r in enumerate(rows) if not ids or r['id'] in ids]
    with ThreadPoolExecutor(max_workers=1 if desktop else 3) as pool, (out/'summary.jsonl').open('w') as summary:
        for result in pool.map(check,selected):
            summary.write(json.dumps(result)+'\n'); summary.flush()
            print(result['plugin'],result['status'],flush=True)
    results = [json.loads(line) for line in (out/'summary.jsonl').read_text().splitlines()]
    for r in results:
        if smoke and r['plugin'] == 'slider-diagram':
            if (r['status'] == 'failure-page' and r['created'] and not r['handshake']
                    and not r['loaded'] and any('plugin-main.html' in s for s in r['load_errors'])):
                continue
            return 1
        if r['status'] != 'opened': return 1
    return 0


if __name__ == '__main__':
    if sys.argv[1:2]==['--open']: open_one(sys.argv[2])
    else: raise SystemExit(batch(sys.argv[1:]))
