"""Run the desktop Impress control and capture painted frames when failure-page is logged.

Run with /usr/bin/python3 (GTK3/X11), xdotool, the suite environment and an isolated
PLUGINHOST_PROFILE_DIR with the candidate installed. Keep captures next to the profile.
Inspect the PNGs: a mapped window or a failure-page log alone is not a visual pass.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import gi
for name in ('Gdk', 'GdkX11', 'Gtk'):
    gi.require_version(name, '3.0')
from gi.repository import Gdk, GdkX11, GLib, Gtk


def run():
    profile = Path(os.environ['PLUGINHOST_PROFILE_DIR']).resolve()
    out = profile.parent
    log = out/'host.log'
    assert profile.is_dir() and not log.exists() and not (out/'open.json').exists()
    display = Gdk.Display.get_default()
    assert display and isinstance(display, GdkX11.X11Display)
    env = dict(os.environ, PLUGINHOST_PLUGIN='slider-diagram', PLUGINHOST_LOG=str(log),
               PLUGINHOST_DATA_DIR=str(out/'data'))
    args = [Path(__file__).with_name('test_r7_open.py'), '--open', 'impress']
    if '--file-ipc' in sys.argv:
        args = [Path(__file__).with_name('probe_slider_file_ipc.py')]
    result = dict(display=display.get_name(), frames=[], profile=str(profile), child=list(map(str,args)))
    def save():
        (out/'capture.json').write_text(json.dumps(result, indent=2)+'\n')
    with (out/'office.log').open('x') as stream:
        proc = subprocess.Popen([Path(env['LO_PROGRAM'])/'python', *args], env=env, stdout=stream, stderr=subprocess.STDOUT)
    start = time.monotonic(); first = None; previous = None; pid = None
    while proc.poll() is None and time.monotonic()-start < 100:
        while GLib.MainContext.default().iteration(False): pass
        if not pid and (out/'open.json').exists():
            try: receipt = json.loads((out/'open.json').read_text())
            except json.JSONDecodeError: continue
            assert receipt['profile'] == '-env:UserInstallation='+profile.as_uri()
            pid = receipt['pid']; result.update(pid=pid, vcl=receipt['vcl']); save()
        if pid and log.exists() and first is None:
            if '|webhost|failure-page|' in log.read_text():
                first = time.monotonic(); result['failure_seen_seconds'] = round(first-start,3); save()
        if first is not None and time.monotonic()-first < 5:
            found = subprocess.run(['xdotool','search','--all','--onlyvisible','--pid',str(pid),
                                    '--name','^Plugin Host$'],capture_output=True,text=True)
            if found.returncode not in (0,1): raise RuntimeError(found.stderr)
            for xid in map(int, found.stdout.split()):
                gw = GdkX11.X11Window.foreign_new_for_display(display,xid)
                if not gw or not gw.is_visible(): continue
                pix = Gdk.pixbuf_get_from_window(gw,0,0,gw.get_width(),gw.get_height())
                if not pix: continue
                digest = hashlib.sha256(pix.get_pixels()).hexdigest()
                if digest==previous or len(result['frames'])>=20: continue
                previous = digest; name = f"frame-{len(result['frames']):02}.png"
                pix.savev(str(out/name),'png',[],[])
                result['frames'].append(dict(file=name,xid=xid,title='Plugin Host',
                    pid=pid,since_failure=round(time.monotonic()-first,3)))
                save()
        time.sleep(.025)
    result['runner_exit'] = proc.wait(timeout=15)
    lines = log.read_text().splitlines() if log.exists() else []
    result['handshakes'] = sum('|protocol|handshake|' in line for line in lines)
    result['load_errors'] = [line for line in lines if '|webhost|load-failed|' in line]
    save(); print(json.dumps(result))
    return result['runner_exit'] or int(not result['frames'] or result['handshakes']!=0 or
               not any('plugin-main.html' in line for line in result['load_errors']))


if __name__ == '__main__': raise SystemExit(run())
