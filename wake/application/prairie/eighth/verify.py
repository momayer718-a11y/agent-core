"""Read-only, offline audit entry point. Standard library, one process."""
from hashlib import sha256
from pathlib import Path
from collections import Counter


def integrity():
    root = Path(__file__).resolve().parent
    manifest = (root/'SHA256.txt').read_text().splitlines()
    expected = {f'{name}.{ext}' for name in ('contact', 'masks', 'rod', 'wall', 'fixed')
                for ext in ('py', 'jsonl')}
    expected.update({'audit.py', 'audit_wall.py', 'audit_fixed.py', 'verify.py', 'demo.py'})
    expected.update(x+'.md' for x in ('PLAN', 'PIVOT', 'BARRIER', 'WALL', 'FIXED',
                                       'CLOSE', 'PROOF', 'REPORT'))
    for line in manifest:
        digest, name = line.split('  ')
        if name not in expected or sha256((root/name).read_bytes()).hexdigest() != digest:
            raise ValueError('file mismatch: '+name)
        expected.remove(name)
    if expected:
        raise ValueError(expected)
    print('matched files', len(manifest), flush=True)


def summary():
    from audit import check, records
    for name, keys, expect in (
        ('contact', 'total fixed strong gaps parity_gaps', (143650, 109488, 32854, 34162, 0)),
        ('masks', 'total fixed strong pairs holes', (720152, 513214, 262106, 24308, 6399)),
        ('rod', 'total jam jam_only multi A B C through_B',
         (1128156, 994498, 795410, 49468, 26870, 2200, 710, 1016)),
        ('wall', 'total possible universal B C', (3175200, 597912, 447710, 3980, 2160)),
    ):
        total = Counter()
        for row in records(name):
            if name != 'wall' or row.get('n') == 7:
                total.update({k: row.get(k, 0) for k in keys.split()})
        check(tuple(total[k] for k in keys.split()) == expect, total)
    totals = Counter()
    for row in records('fixed'):
        totals[row['mode']] += row['total']
    check(totals == dict(all=20160, wide=31536, limited=741, bounds=1044), totals)


if __name__ == '__main__':
    integrity()
    from audit import audit
    from audit_wall import audit_wall
    from audit_fixed import audit_fixed
    audit()
    audit_wall()
    audit_fixed()
    summary()
    print('OK')
