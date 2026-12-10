"""Resolve one Linux Office installation for the launcher, installer and open tests."""
import os
from pathlib import Path
import shlex
import shutil


def office_paths(env):
    requested = env.get('LO_EXECUTABLE') or env.get('LIBREOFFICE')
    if requested:
        launcher = Path(shutil.which(requested) or requested).absolute()
        program = launcher.resolve().parent
    else:
        program = Path(env.get('LO_PROGRAM') or (
            '/opt/libreoffice7.5/program' if Path('/opt/libreoffice7.5/program/soffice').is_file()
            else '/usr/lib/libreoffice/program')).resolve()
        launcher = program / 'soffice'
    alter = launcher.resolve().name == 'aoffice'
    return dict(LO_EXECUTABLE=str(launcher), LO_PROGRAM=str(program),
                UNOPKG=env.get('UNOPKG') or str(program / 'unopkg'),
                LO_LIB_DIR=str((program.parent / 'libs') if alter else program),
                LO_PRODUCT='AlterOffice' if alter else 'LibreOffice')


if __name__ == '__main__':
    for key, value in office_paths(os.environ).items():
        print(f'{key}={shlex.quote(value)}')
