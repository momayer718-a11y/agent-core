"""Read-only deterministic reconstruction. Run with python3.14 -B verify.py."""
import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError('Run without -O')

import banks
import wings
import ring
import independent
import phase
import witness

ROOT = Path(__file__).resolve().parent


def manifest():
    rows = (ROOT/'SHA256.txt').read_text().splitlines()
    names = set()
    for row in rows:
        digest, name = row.split('  ')
        assert name == Path(name).name and name not in names
        names.add(name)
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    assert names == {p.name for p in ROOT.iterdir() if p.is_file() and p.name != 'SHA256.txt'}
    for md in ROOT.glob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', md.read_text()):
            assert link.split('#')[0] in names, (md, link)


def replay(module):
    data = module.collect()
    expected = (ROOT/(module.__name__+'.json')).read_text()
    assert json.dumps(data, separators=(',', ':'))+'\n' == expected, module.__name__
    print(module.__name__, len(data['rows']), data['summary'], flush=True)
    return data


def first():
    data = replay(banks)
    assert data['summary']['labelled_00_01_10_11'] == [70304, 0, 0, 70304]
    assert len(data['rows']) == 84 and data['summary']['both_failures'] == 36
    for row in data['rows']:
        m, r, T = row['m'], row['r'], row['T']
        assert row['direct']['call'] and row['cross']['call']
        assert row['direct']['paths']['normal'] == '1'*(T+1)
        assert row['cross']['paths']['normal'] == '10'*(T//2)+'1'
        assert all(s[-1] == row['cross']['paths'][k][-1] for k, s in row['direct']['paths'].items())
        for key, cost in [('cut', m-r+1), ('both', min(r, m-r+1))]:
            assert row[key]['witness']['b'] == cost
            assert [bool(u['different']) for u in row[key]['reach']] == [i >= cost for i in range(m+1)]


def second():
    data = replay(wings)
    assert data['summary']['labelled'] == [853752, 7620, 7620, 146816]
    assert [data['summary'][k]['pairs'] for k in ('1', '0', '-1')] == [210, 35, 30]
    assert sum(x['once']['b'] > x['multi']['b'] for x in data['rows']) == 80
    for row in data['rows']:
        m, r, d, T = (row[k] for k in ('m', 'r', 'd', 'T'))
        checks = row['controls']
        assert checks['calls'] == [True, True]
        assert checks['paths']['normal'] == ['1'*(T+1), '10'*(T//2)+'1']
        assert all(a[-1] == b[-1] for a, b in checks['paths'].values())
        for mode in wings.MODES:
            cert = row[mode]
            cost = m-r+1
            if mode != 'cut':
                cost = 1 if d <= 0 else min(cost, d+int(T > 2 and mode == 'once'))
            assert cert['b'] == cost and len(cert['relaxed']) == cost
            assert all(not v for v in cert['relaxed'][:-1])
            assert cert['relaxed'][-1]
            if mode == 'cut':
                assert cert['start'] == (1 << (r+1))-1
                assert not any(bit for seq in cert['edits'].values() for j, bit in seq)
            if mode == 'once':
                assert len(cert['edits']) == 1
            for t, seq in cert['edits'].items():
                assert 0 < t < T and len(seq) == len({j for j, bit in seq}) <= cost
            assert (cert['traces'][0][-1] ^ cert['traces'][1][-1]) & 1


def third():
    data = replay(ring)
    for rule, wins in [('separate', 0), ('pooled', 27600)]:
        stats = data['summary']
        assert stats[rule+'_pairs'] == stats[rule+'_false_yes'] == 690
        assert stats[rule+'_true_miss'] == stats[rule+'_extra_disagree'] == 0
        assert stats[rule+'_foreign_count'] == 145400
        assert stats[rule+'_foreign_win_0'] == stats[rule+'_foreign_win_1'] == wins
        for w in data['rows']:
            n, q = w['n'], w['q']
            assert w[rule][0]['baseline']['normal'] == '1'*(3*n+1)
            assert w[rule][1]['baseline']['normal'].find('1', 1) == (n+1)//2
            lo, hi = '0'*(n+1), '1'*(n+1)
            rle = [[5*q, hi], [(n-3)*5*q, lo], [5*q, hi]] if wins else [[(n-1)*5*q, lo]]
            for graph in w[rule]:
                assert graph['foreign'] == rle
            for op, b in [('double', 2*q), ('fence', q), ('single', 1)]:
                item = w['examples'][op]
                assert item['cost'] == b
                assert [a[2*n:] for a in item['x']] == ([hi, lo] if op == 'single' else [lo, hi])
    for move in (0, 1):
        for k, (start, pooled, edits) in ring.designs(8, 2).items():
            if pooled:
                continue
            schedule = {t: {(i, j) for i, mask, bit in seq for j in range(10) if mask >> j & 1}
                        for t, seq in edits.items() if t < 16}
            states = witness.simulate(move, witness.START, schedule)
            expected = ring.path(start, 2, move, False, edits)
            for t, s in enumerate(states):
                full = {(i, j) for i, mask in enumerate(expected[t]) for j in range(10) if mask >> j & 1}
                assert s == full - schedule.get(t, set())
    stats = replay(independent)['summary']
    assert stats['random_pairs'] == 1024 and stats['tail_vectors'] == 26112
    assert stats['random_splits'] == 0 and stats['contact_checks'] == 79353120
    assert all(stats[k+'_fails'] == 0 and stats[k+'_pairs'] == 64 for k in ('double', 'fence', 'single'))
    assert replay(phase)['summary'] == dict(runs=5460, whole=280, wrong_phase=0, partial=2450, failed_x=0)


if __name__ == '__main__':
    manifest()
    first()
    second()
    third()
    print('OK')
