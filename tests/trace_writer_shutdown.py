"""Capture a native stop during either existing Writer cycle; launch with system Python.

Usage: python3 tests/trace_writer_shutdown.py {properties,hello-world} RUN_DIR
Set the usual desktop/suite environment. For hello-world install the candidate into
RUN_DIR/profile first. Use a new run directory; do not share profiles or UNO ports.
TRACE_WRITER_UI_QUIT=1 selects File → Quit on the surviving frame after document close.
TRACE_WRITER_QUIT_FRAME=1 opens a blank Writer frame after the two closes for either quit route.
TRACE_WRITER_MESSAGES=1 records Linux x86-64 callback threads during the final quit.
TRACE_WRITER_JNI=1 with message tracing attaches before opening the third Writer frame.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def wait_file(path, timeout, proc=None):
    end = time.monotonic() + timeout
    while not path.exists():
        if proc and proc.poll() is not None:
            raise RuntimeError(f'Writer cycle exited before {path.name}: {proc.returncode}')
        if time.monotonic() >= end:
            raise RuntimeError(f'Timed out waiting for {path.name}')
        time.sleep(.1)


def quit_from_menu(office, out, timeout=20):
    from com.sun.star.accessibility.AccessibleRole import MENU_BAR
    from com.sun.star.lang import DisposedException
    frame = office.desktop.CurrentFrame
    result = {'frames': office.desktop.Frames.Count, 'active_frame': frame is not None,
              'sent': False}
    dest = out/'quit.json'
    def save(): dest.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    save()
    if frame is None:
        raise RuntimeError('No active Office frame after document close: File → Quit unavailable')
    def children(parent):
        return (parent.getAccessibleChild(i).AccessibleContext for i in range(parent.AccessibleChildCount))
    window = frame.ContainerWindow.AccessibleContext
    bar = next(c for c in children(window) if c.AccessibleRole == MENU_BAR)
    menu = next(c for c in children(bar) if c.AccessibleName in ('Файл', 'File'))
    items = list(children(menu))
    result.update(window=window.AccessibleName, menu=menu.AccessibleName,
                  items=[c.AccessibleName for c in items]); save()
    item = next(c for c in items if c.AccessibleName in ('Выйти из AlterOffice','Exit AlterOffice','Quit AlterOffice','Quit','Exit'))
    result.update(command=item.AccessibleName, sent=True); save()
    try:
        result['returned'] = item.doAccessibleAction(0)
    except DisposedException:
        result['reply'] = 'bridge disposed; check process status'
    save()
    if result.get('returned') is False: raise RuntimeError('File → Quit not accepted')
    office.proc.wait(timeout=timeout)
    office.desktop = None  # The process exited; skip terminate() in the harness.


def open_quit_frame(office, out):
    import harness
    from test_upstream_datepicker import open_document_via_ipc
    before = office.desktop.Frames.Count
    if before and os.environ.get('TRACE_WRITER_UI_CLOSE') == '1':
        # File → Close can leave the Start Center in place of the last document.
        frame = office.desktop.CurrentFrame
        service = frame.Controller.ImplementationName
        (out/'before-third.json').write_text(json.dumps({'frames':before,'controller':service})+'\n')
        assert before == 1 and frame.Controller.Model is None, service
    else:
        assert before == 0
    doc = open_document_via_ipc(harness, office, 'writer')
    assert not doc.isModified()
    assert office.desktop.Frames.Count == 1 and doc.CurrentController.Frame == office.desktop.CurrentFrame
    (out/'quit-frame.json').write_text(json.dumps({'module':doc.Identifier,'uid':doc.RuntimeUID,
                                                   'frames':office.desktop.Frames.Count})+'\n')


def cycle(kind, out):
    import harness
    from test_r7_open import open_one, profile_backend
    from probe_writer_properties_cycle import run

    original = harness.checked_office

    class TracedOffice:
        def __init__(self):
            self.checked = original()

        def __enter__(self):
            office = self.checked.__enter__()
            return office

        def __exit__(self, *exc):
            (out/'phase.txt').write_text('cycle failed before shutdown\n' if exc[0] else 'cycle complete; entering shutdown\n')
            if not exc[0]:
                try:
                    quit_frame = os.environ.get('TRACE_WRITER_QUIT_FRAME') == '1'
                    early = os.environ.get('TRACE_WRITER_JNI') == '1'
                    if quit_frame and not early:
                        open_quit_frame(self.checked.office, out)
                    pid, vcl = profile_backend(harness.profile_arg())
                    info = dict(pid=pid, vcl=vcl, profile=harness.profile_arg(), cycle=kind)
                    tmp = out/'target.tmp'
                    tmp.write_text(json.dumps(info)+'\n'); tmp.rename(out/'target.json')
                    wait_file(out/'attached', 90)
                    if quit_frame and early:
                        open_quit_frame(self.checked.office, out)
                    if os.environ.get('TRACE_WRITER_UI_QUIT') == '1':
                        quit_from_menu(self.checked.office, out)
                except BaseException:
                    if os.environ.get('TRACE_WRITER_UI_QUIT') == '1':
                        (out/'cleanup.txt').write_text('UI quit incomplete; harness failure cleanup follows\n')
                    self.checked.__exit__(*sys.exc_info())
                    raise
            return self.checked.__exit__(*exc)

        def __getattr__(self, name):
            return getattr(self.checked, name)

    harness.checked_office = TracedOffice
    if kind == 'properties':
        run()
    else:
        sys.argv.append('--cycle')
        open_one('writer')


def trace(kind, out):
    out.mkdir(parents=True, exist_ok=True)
    profile = out/'profile'
    if (kind == 'properties') == profile.exists():
        raise ValueError('Properties requires an absent profile; Hello World requires an installed one')
    cmd = out/'capture.gdb'
    with cmd.open('x') as f:
        f.write('''set pagination off
set confirm off
set print thread-events off
handle SIGPIPE SIGUSR1 SIGUSR2 nostop noprint pass
python
import os, pathlib
out = pathlib.Path(os.environ['TRACE_WRITER_DIR'])
if os.environ.get('TRACE_WRITER_MESSAGES') == '1':
    exec((pathlib.Path(os.environ['TRACE_WRITER_PROBE'])).read_text())
(out/'attached').touch()
end
continue
python
if gdb.selected_thread() is not None:
    print('=== First native stop ===', flush=True)
    print((out/'phase.txt').read_text() if (out/'phase.txt').exists() else 'cycle still in progress')
    gdb.execute('info program')
    gdb.execute('bt 80')
    gdb.execute('thread apply all bt 12')
    if os.environ.get('TRACE_WRITER_MESSAGES') == '1':
        # A runtime may handle the first signal. Keep subsequent stops and their LWPs.
        for _ in range(32):
            t = gdb.selected_thread()
            if t is None: break
            print(f'SIGNAL_TRACE pid={t.ptid[0]} lwp={t.ptid[1]} thread={t.name}', flush=True)
            gdb.execute('info program')
            gdb.execute('bt 20')
            gdb.execute('continue')
    else:
        gdb.execute('handle SIGSEGV SIGABRT SIGBUS SIGILL SIGFPE nostop noprint pass')
        gdb.execute('continue')
end
''')
    env = dict(os.environ, PLUGINHOST_PROFILE_DIR=str(profile), PLUGINHOST_LOG=str(out/'host.log'),
               PLUGINHOST_DATA_DIR=str(out/'data'), PLUGINHOST_PLUGIN='hello-world')
    with (out/'cycle.log').open('x') as log:
        child = subprocess.Popen([Path(env['LO_PROGRAM'])/'python', __file__, kind, out, '--child'],
                                 env=env, stdout=log, stderr=subprocess.STDOUT)
    wait_file(out/'target.json', 75, child)
    pid = json.loads((out/'target.json').read_text())['pid']
    # Replace the ancestor process: default Linux ptrace_scope permits this attachment.
    os.environ.update(TRACE_WRITER_DIR=str(out), TRACE_WRITER_PROBE=str(Path(__file__).with_name('writer_message_probe.gdb.py').resolve()), DEBUGINFOD_URLS='')
    with (out/'native.log').open('x') as log:
        os.dup2(log.fileno(), 1); os.dup2(log.fileno(), 2)
    os.execlp('gdb','gdb','-nx','-batch','-p',str(pid),'-x',str(cmd))


if __name__ == '__main__':
    kind, dest = sys.argv[1:3]
    if kind not in ('properties', 'hello-world'): raise SystemExit(__doc__)
    (cycle if '--child' in sys.argv else trace)(kind, Path(dest).resolve())
