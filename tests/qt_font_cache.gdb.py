"""GDB-only diagnostic. Offsets and registers checked against this x86-64 ELF."""
import hashlib
import json
import os
from pathlib import Path
import time

import gdb

out = Path(os.environ['TRACE_WRITER_DIR'])
pid = gdb.selected_inferior().pid
lib = Path('/usr/lib/x86_64-linux-gnu/libQt5XcbQpa.so.5.15.13')
if hashlib.sha256(lib.read_bytes()).hexdigest() != '99b473388b35f877f455f8c9f58ac2e9a3ac0945b619a809888e8fb783c92e5c':
    raise RuntimeError('Unsupported Qt5 XCB build')
base, = [int(s.split('-')[0], 16) for s in Path(f'/proc/{pid}/maps').read_text().splitlines()
         if s.endswith(str(lib)) and int(s.split()[2], 16) == 0]
stream = (out/'faces.jsonl').open('x', buffering=1)


def event(label, **fields):
    t = gdb.selected_thread()
    if label == 'erase-lookup' and fields['node'] == fields['sentinel']:
        fields['stack'] = gdb.execute('bt 80', to_string=True).splitlines()
    print(json.dumps(dict(event=label, ns=time.monotonic_ns(), pid=pid, lwp=t.ptid[1],
                          thread=t.name, **fields)), file=stream)


class Returned(gdb.FinishBreakpoint):
    def __init__(self, face):
        super().__init__(internal=True)
        self.face = face

    def stop(self):
        event('delete-returned', face=self.face)
        return False


class Site(gdb.Breakpoint):
    def __init__(self, offset, label, **fields):
        super().__init__(f'*{base + offset:#x}', internal=True)
        self.label, self.fields = label, fields

    def stop(self):
        fields = {k:hex(int(gdb.parse_and_eval(v))) for k,v in self.fields.items()}
        event(self.label, **fields)
        if self.label == 'delete': Returned(fields['face'])
        return False


# Insert is after publishing the node. node == sentinel at erase-lookup skips erase.
# Cache denotes QtFreetypeData*, not its backing QHashData.
Site(0xdeb72, 'insert', face='$r14', cache='$r12', node='$rax')
Site(0xde7ec, 'replace', face='$r14', cache='$r12', node='$rax')
Site(0xdb322, 'last-release', face='$rdi')
Site(0xdb398, 'erase-lookup', face='$rbx', cache='$r13', node='$rsi', sentinel='$rax')
Site(0xdb3a0, 'erase', face='$rbx', cache='$r13', node='$rsi', value='*(unsigned long*)($rsi+0x28)')
Site(0xdb404, 'delete', face='$rbx')  # sized operator delete(this, 0x868), tail call
Site(0xd8b7c, 'shutdown-lookup', face='$r12', cache='$r13', node='$rbx')
for sig in ('SIGPIPE','SIGUSR1','SIGUSR2','SIGSEGV','SIGABRT','SIGBUS','SIGILL','SIGFPE'):
    gdb.execute(f'handle {sig} nostop noprint pass')
(out/'attached').touch()
