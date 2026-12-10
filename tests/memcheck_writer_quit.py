"""AlterOffice suite Python: memcheck_writer_quit.py {properties,hello-world} NEW_RUN_DIR.

For hello-world install the candidate into NEW_RUN_DIR/profile first. Use a separate
directory for each arm. Only the initial suite launcher receives --valgrind; normal
document opens use the same profile via IPC. Keep the per-PID Memcheck reports.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import harness
from probe_writer_properties_cycle import properties
from test_r7_open import activate_host, check_focus, visible_hosts
from test_upstream_datepicker import current_document
from trace_writer_shutdown import quit_from_menu


def run(kind, out):
    out.mkdir(parents=True, exist_ok=True)
    profile = out/'profile'
    assert (kind == 'hello-world') == profile.exists()
    os.environ.update(PLUGINHOST_PROFILE_DIR=str(profile), PLUGINHOST_LOG=str(out/'host.log'),
                      PLUGINHOST_DATA_DIR=str(out/'data'), PLUGINHOST_PLUGIN='hello-world')
    result = {'kind': kind, 'phases': []}
    receipt = out/'memcheck.json'
    receipt.touch(exist_ok=False)
    def save(): receipt.write_text(json.dumps(result, indent=2)+'\n')
    def phase(name):
        result['phases'].append([name, time.time(), report.stat().st_size if report else None]); save()
    report = None
    dumps = set(profile.rglob('*.dmp'))
    cmd = [harness._soffice_executable(), '--valgrind', '--norestore', '--nologo', '--nodefault',
           harness.profile_arg(), f'--accept=socket,host=localhost,port={harness.PORT};urp;']
    env = harness.linux_plugin_environment()
    env['VALGRIND_OPTS'] = f'--time-stamp=yes --leak-check=no --undef-value-errors=no --log-file={out}/vg.%p.log'
    result.update(cmd=cmd, checker_options=env['VALGRIND_OPTS']); phase('launch')
    office = harness.Office()
    office.proc = subprocess.Popen(cmd, env=env)
    try:
        ctx = harness.uno.getComponentContext()
        resolver = ctx.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',ctx)
        end = time.monotonic() + 180
        while True:
            try:
                office.ctx = resolver.resolve(f'uno:socket,host=localhost,port={harness.PORT};urp;StarOffice.ComponentContext'); break
            except Exception:
                if office.proc.poll() is not None or time.monotonic() >= end: raise
                time.sleep(.25)
        office.desktop = office.ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',office.ctx)
        reports = [p for p in out.glob('vg.*.log') if '/aoffice.bin ' in p.read_text(errors='replace')[:5000]]
        live = [p for p in reports if Path('/proc',p.name.split('.')[1]).exists()]
        assert len(live)==1, reports
        report = live[0]; pid = int(report.name.split('.')[1]); result.update(pid=pid, report=report.name)
        maps = Path(f'/proc/{pid}/maps').read_text(); assert 'libvclplug_qt5lo.so' in maps
        result['vcl']='qt5'; phase('connected')
        for i in range(1,4):
            assert current_document(office, 'writer') is None
            mark = harness.log_mark(); phase(f'open-{i}')
            subprocess.run([cmd[0], '--norestore', '--nologo', '--nodefault', harness.profile_arg(), '--writer'],
                           env=harness.linux_plugin_environment(), check=True, timeout=360)
            end = time.monotonic()+120
            while not (doc := current_document(office, 'writer')):
                if time.monotonic()>=end: raise RuntimeError('No Writer document')
                time.sleep(.2)
            assert not doc.isModified()
            frame = doc.CurrentController.Frame
            phase(f'document-{doc.RuntimeUID}')
            if i==3: break
            if kind=='hello-world':
                activate_host(office,frame,{})
                for signal in ('|protocol|handshake|hello-world|','|webhost|loaded'):
                    assert harness.wait_for_new_log(mark,lambda line: signal in line,timeout=360),signal
                wins = visible_hosts(pid); assert wins
                check_focus(doc,wins[0]); phase(f'hello-world-{i}')
            else:
                tab = properties(frame)
                assert 'PluginHostDeck' not in frame.Controller.Sidebar.Decks.ElementNames
                tab.grabFocus(); frame.ComponentWindow.setFocus(); phase(f'properties-{i}')
            doc.close(True); phase(f'closed-{i}')
        phase('File-Quit'); quit_from_menu(office,out,timeout=240); phase('process-exited')
    finally:
        result['status_before_cleanup'] = office.proc.poll()
        if office.proc.poll() is None: office.stop()
        result['new_dumps'] = [str(p.relative_to(profile)) for p in set(profile.rglob('*.dmp'))-dumps]; save()


if __name__ == '__main__':
    kind,dest=sys.argv[1:]; assert kind in ('properties','hello-world')
    run(kind,Path(dest).resolve())
