"""System Python: trace_qt_font_cache.py NEW_RUN_DIR (AlterOffice Qt5 desktop env).

No OXT. Reuse the two-document Properties cycle and third-frame File → Quit.
Arm the build-specific GDB probe at the first IPC open, before Writer has a frame.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from trace_writer_shutdown import cycle, wait_file


def child(out):
    import harness
    import probe_writer_properties_cycle as properties
    from test_r7_open import profile_backend

    original = properties.open_document_via_ipc

    def first_open(*args, **kwargs):
        pid, vcl = profile_backend(harness.profile_arg())
        assert vcl == ['qt5']
        tmp = out/'ready.tmp'
        tmp.write_text(json.dumps(dict(pid=pid, vcl=vcl, profile=harness.profile_arg())))
        tmp.rename(out/'ready.json')
        wait_file(out/'attached', 90)
        properties.open_document_via_ipc = original
        return original(*args, **kwargs)

    properties.open_document_via_ipc = first_open
    cycle('properties', out)


def trace(out):
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(PLUGINHOST_PROFILE_DIR=str(out/'profile'), TRACE_WRITER_UI_QUIT='1',
                      TRACE_WRITER_QUIT_FRAME='1', TRACE_WRITER_DIR=str(out), DEBUGINFOD_URLS='')
    with (out/'cycle.log').open('x') as log:
        proc = subprocess.Popen([Path(os.environ['LO_PROGRAM'])/'python', __file__, out, '--child'],
                                stdout=log, stderr=subprocess.STDOUT)
    wait_file(out/'ready.json', 75, proc)
    pid = json.loads((out/'ready.json').read_text())['pid']
    probe = Path(__file__).with_name('qt_font_cache.gdb.py').resolve()
    with (out/'native.log').open('x') as log:
        os.dup2(log.fileno(), 1); os.dup2(log.fileno(), 2)
    # ptrace_scope=1: the debugger must be Writer's ancestor, not a sibling.
    os.execlp('gdb','gdb','-nx','-batch','-p',str(pid),'-ex','set pagination off',
              '-ex','set print thread-events off','-ex',f'source {probe}','-ex','continue')


if __name__ == '__main__':
    dest = Path(sys.argv[1]).resolve()
    if '--child' in sys.argv: child(dest)
    else: raise SystemExit(trace(dest))
