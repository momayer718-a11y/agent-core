"""Read-only, single-process verification of the frozen surveys and witnesses."""
from hashlib import sha256
from pathlib import Path


def integrity():
    root = Path(__file__).resolve().parent
    names = {s+ext for s in ('single', 'pair', 'reuse', 'sweep', 'ask')
             for ext in ('.py', '.jsonl')}
    names.update(('audit.py', 'audit_late.py', 'demo.py', 'verify.py'))
    names.update(stem+'.md' for stem in ('PLAN', 'PIVOT', 'REUSE', 'SWEEPS',
                                         'QUESTIONS', 'CLOSE', 'PROOF', 'REPORT'))
    for row in (root/'SHA256.txt').read_text().splitlines():
        expected, f = row.split('  ')
        if f not in names or sha256((root/f).read_bytes()).hexdigest() != expected:
            raise ValueError(('file mismatch', f))
        names.remove(f)
    if names:
        raise ValueError(('missing digest', names))
    print('file check passed', flush=True)


def certificate():
    # Extracted five-question tree for three inputs; the first answer
    # fixes the polarity. The transcript must separate all 30 responses.
    from audit_late import templates
    from audit import demand, data
    heard = set()
    for f in templates(3):
        if f[5] == f[0]:
            indices = (0, 5, 3, 6 if f[3] == f[0] else 2, 7)
        else:
            indices = (0, 5, 1, 6 if f[1] == f[0] else 3, 7)
        heard.add(''.join(f[i] for i in indices))
    demand(len(heard) == 30, 'three-input strategy')
    expected = {
        2: (21, 228, 220, 8, 14, 8),
        3: (467061, 3841506, 3831810, 9696, 12426, 8544)
    }
    for n, numbers in expected.items():
        rows = [r for r in data('pair') if r['n'] == n]
        counts = (rows[0]['total'],) + tuple(sum(r[k] for r in rows) for k in
                                           ('full', 'cut', 'needs_link', 'needs_both', 'silent_link'))
        demand(counts == numbers, counts)
        slots = {r['table'] for r in data('single') if r['n'] == n and r['by_size'][3]['correct']}
        demand(slots == {r['table'] for r in rows if r['full']}, n)
        frozen = [r for r in data('reuse') if r['n'] == n and 'pairs' in r]
        demand(sum(r['universal'] for r in frozen) == (17 if n == 2 else 12161), n)
        demand(sum(r['parity'] for r in frozen) == (17 if n == 2 else 17705), n)
    print('contact witnesses and question certificate passed')


if __name__ == '__main__':
    integrity()
    from audit import early
    from audit_late import late
    early()
    late()
    certificate()
    print('OK')
