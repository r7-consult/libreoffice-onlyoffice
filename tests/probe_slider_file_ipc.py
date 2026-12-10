"""Child for capture_slider_failure.py --file-ipc: open a one-slide scratch file normally."""
import json
import os
from pathlib import Path
import subprocess
import time

import harness
from test_r7_open import activate_host, profile_backend, visible_hosts


def run():
    out = Path(os.environ['PLUGINHOST_PROFILE_DIR']).parent
    slide = out/'control.fodp'
    with slide.open('x') as f:
        f.write('''<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" office:version="1.3"
 office:mimetype="application/vnd.oasis.opendocument.presentation">
 <office:body><office:presentation><draw:page draw:name="Control"/></office:presentation></office:body>
</office:document>''')
    checked = harness.checked_office()
    rec = dict(profile=harness.profile_arg(),file=slide.as_uri())
    def save(): (out/'open.json').write_text(json.dumps(rec)+'\n')
    try:
        with checked as office:
            ipc = subprocess.Popen([harness._soffice_executable(),harness.profile_arg(),str(slide)],
                                   env=harness.linux_plugin_environment())
            end = time.monotonic()+15
            while time.monotonic()<end:
                doc = office.desktop.CurrentComponent
                if doc and getattr(doc,'URL',None)==slide.as_uri(): break
                time.sleep(.15)
            else: raise RuntimeError('Scratch presentation did not open via ordinary IPC')
            assert doc.supportsService('com.sun.star.presentation.PresentationDocument')
            rec['module']=doc.Identifier; rec['pid'],rec['vcl']=profile_backend(harness.profile_arg())
            rec['sidebar']={}; save(); activate_host(office,doc.CurrentController.Frame,rec['sidebar']); save()
            end=time.monotonic()+15
            while time.monotonic()<end and checked.proc.poll() is None: time.sleep(.1)
            rec['windows_after_observation']=visible_hosts(rec['pid']); save()
            doc.close(True); rec['closed']=True; save()
            ipc.wait(timeout=5)
    finally:
        if hasattr(checked,'proc'): rec['exit_status'],rec['new_dumps']=checked.shutdown_details()
        save()


if __name__ == '__main__': run()
