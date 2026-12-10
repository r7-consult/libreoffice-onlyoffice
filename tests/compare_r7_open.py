"""Compare two completed open-only summaries by catalog ID (not shared plugin GUID)."""
import csv
import json
from collections import Counter
from pathlib import Path
import sys


def load(path, expected):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    indexed = {r['plugin']: r for r in rows}
    if len(indexed) != len(rows) or set(indexed) != expected:
        raise ValueError(f'{path}: duplicate, missing, or unexpected package IDs')
    return indexed


def compare(baseline, candidate):
    catalog = Path(__file__).resolve().parents[1]/'docs/r7-catalog.tsv'
    with catalog.open() as f:
        ids = {row['id'] for row in csv.DictReader(f, delimiter='\t')}
    a, b = (load(path, ids) for path in (baseline, candidate))
    fields = ('editor', 'status', 'created', 'loaded', 'handshake')
    return dict(packages=len(ids), baseline=Counter(r['status'] for r in a.values()),
                candidate=Counter(r['status'] for r in b.values()),
                baseline_handshakes=sum(r['handshake'] is True for r in a.values()),
                candidate_handshakes=sum(r.get('handshake') is True for r in b.values()),
                changes={k: {f: [a[k].get(f), b[k].get(f)] for f in fields
                             if a[k].get(f) != b[k].get(f)} for k in sorted(ids)
                         if any(a[k].get(f) != b[k].get(f) for f in fields)},
                candidate_exceptions={k: b[k]['status'] for k in sorted(ids) if b[k]['status'] != 'opened'},
                candidate_clean_shutdowns=sum(r.get('clean_shutdown') is True for r in b.values()))


if __name__ == '__main__':
    print(json.dumps(compare(*sys.argv[1:]), indent=2))
