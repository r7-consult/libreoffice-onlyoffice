"""Check split bin/lib installation, profile identity and VCL inheritance at process boundaries."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as work:
    base = Path(work).resolve()
    binaries = base/'suite with spaces/binaries'
    binaries.mkdir(parents=True)
    libs = binaries.parent/'libs'
    libs.mkdir()
    trace = base/'trace'
    for name in ('aoffice', 'unopkg'):
        tool = binaries/name
        tool.write_text('''#!/usr/bin/python3
import json, os, sys
with open(os.environ['TRACE'], 'a') as f:
    print(json.dumps([sys.argv[1:], os.getenv('LD_LIBRARY_PATH'), os.getenv('SAL_USE_VCLPLUGIN')]), file=f)
if '--version' in sys.argv: print('AlterOffice 2026.2.1.1 fixture')
''')
        tool.chmod(0o755)
    launcher = base/'alteroffice'
    launcher.symlink_to(binaries/'aoffice')
    profile = base/'profile #1'
    profile_arg = '-env:UserInstallation='+profile.as_uri()
    package = base/'host.oxt'
    package.touch()
    for requested in (None, 'qt5'):
        env = dict(PATH=os.defpath, LO_EXECUTABLE=str(launcher), TRACE=str(trace),
                   LD_LIBRARY_PATH='/test-parent', PH_PROFILE_DIR=str(profile), PH_OXT=str(package))
        if requested: env['SAL_USE_VCLPLUGIN'] = requested
        trace.write_text('')
        subprocess.run([ROOT/'run-calc.sh'], env=env, check=True)
        version, add, listing, launch = map(json.loads, trace.read_text().splitlines())
        assert version[0] == ['--version']
        assert add == [[profile_arg, 'add', '--force', str(package)], str(libs)+':/test-parent', requested], add
        assert listing == [[profile_arg, 'list'], str(libs)+':/test-parent', requested]
        assert launch[0][:2] == [profile_arg,'--calc'] and launch[1:] == ['/test-parent',requested]
print('check_alteroffice_launcher: PASS (inherited and explicit VCL; one suite/profile)')
