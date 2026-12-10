"""Summarize address errors in the recorded Writer PID only; never filter the raw log."""
import json
import re
import sys
from collections import Counter
from pathlib import Path


def summarize(out):
    receipt = json.loads((out/'memcheck.json').read_text())
    data = (out/receipt['report']).read_bytes()
    phases = [(name, offset) for name, _, offset in receipt['phases'] if offset is not None]
    errors = []
    separator = re.compile(rb'^==[^\n]*?== ?$', re.M)
    for m in re.finditer(rb'^==[^\n]*?== (?:Invalid (?:read|write|free)|Mismatched free|Jump to the invalid address)[^\n]*', data, re.M):
        end = separator.search(data,m.end())
        block = data[m.start():end.start() if end else len(data)].decode(errors='replace')
        phase = next((name for name, off in reversed(phases) if off<=m.start()), 'startup')
        family = ('stack-below-SP' if 'below stack pointer' in block else
                  'freed-block' if re.search(r"block of size .* free'd",block) else 'other')
        errors.append(dict(phase=phase, family=family, line=block.splitlines()[0],
                           stack=block.splitlines()[1:8],
                           address=[s for s in block.splitlines() if ' Address ' in s or 'below stack pointer' in s]))
    def first(pred): return next((e for e in errors if pred(e)), None)
    print(json.dumps(dict(pid=receipt['pid'], status=receipt.get('status_before_cleanup'),
                          contexts=Counter(e['family'] for e in errors), first=first(lambda e: True),
                          first_non_stack=first(lambda e:e['family']!='stack-below-SP'),
                          first_freed=first(lambda e:e['family']=='freed-block'),
                          first_at_quit=first(lambda e:e['phase']=='File-Quit' and e['family']!='stack-below-SP')),
                     indent=2))


if __name__ == '__main__': summarize(Path(sys.argv[1]))
