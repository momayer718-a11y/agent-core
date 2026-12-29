"""Reconstruct the study from its local directory, without writing any files."""
import sys
sys.dont_write_bytecode = True
import csv
import hashlib
import re
from collections import Counter, defaultdict
from math import gcd
from pathlib import Path

import audit_motion
import audit_delay
import audit_replay
import brake
import cam
import delay
import draw
import orbits
import replay
from ledger import render, require


ROOT = Path(__file__).resolve().parent


def check_files():
    entries = set()
    for line in (ROOT/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
        digest, name = line.split('  ')
        require(name == Path(name).name and name not in entries, name)
        file = ROOT/name
        require(not file.is_symlink() and file.stat().st_size < 4000000, name)
        require(hashlib.sha256(file.read_bytes()).hexdigest() == digest, name)
        entries.add(name)
    require(len(entries) == 52, len(entries))
    for name in entries:
        if name.endswith('.md'):
            links = re.findall(r'\]\(([^)]+)\)', (ROOT/name).read_text(encoding='utf-8'))
            for link in links:
                require(link in entries or link == 'SHA256SUMS.txt', (name, link))
    return entries


def rows(name):
    with (ROOT/(name+'.csv')).open(encoding='ascii') as f:
        yield from csv.DictReader(f)


def totals(dataset, fields, **filters):
    entries = [r for r in rows(dataset) if all(r[k] == v for k, v in filters.items())]
    return tuple(sum(int(r[key]) for r in entries) for key in fields.split())


def reconstruct(fn, checked):
    data = fn()
    for name, fields, items in data:
        file = name+'.csv'
        require(file not in checked, file)
        require(render(fields, items) == (ROOT/file).read_bytes(), file)
        checked.add(file)
    print('Rebuilt', len(data), 'tables from', fn.__module__, flush=True)


def original():
    wanted = dict(live=(7984,14,32,0,0), one=(0,8030,0,7984,0),
                  two=(7914,16,100,70,0), late=(8022,2,6,4,42))
    for key, expected in wanted.items():
        selected = [z for z in rows('rates') if z['drive'] == key and int(z['n']) > 1]
        fields = 'exact keep_zero keep_other live_win live_loss'.split()
        values = tuple(sum(int(r[f]) for r in selected) for f in fields)
        require(values == expected and all(r['cut'] == '0' for r in selected), key)
    for r in rows('contacts'):
        require(r['follow_flip'] == '1', r)
        require(int(r['natural_match']) == 1+int(bool(r['kept'])), r)
        if r['drive'] == 'live' and int(r['n']) % 2 == 0:
            require(not r['kept'], r)


def shapes():
    fields = 'cases live_wrong fixed_wrong one_wrong gain loss live_silent silent_wrong cut'
    require(totals('orbits', fields) == (494792,1518,3896,3896,2490,112,45242,360,0),
            'second experiment')
    number = 0
    for row in rows('mistaken'):
        x, y, h = row['x'], row['y'], int(row['h'])
        n, m = len(x), len(y)
        i = int(row['phase'])
        cycle = n//gcd(n,h+1)
        require(cycle % m == 0 and ((h+1) == int(row['step'])), row)
        require(row['first_m'] == y[i:]+y[:i], row)
        require(row['tail'] == row['first_m']*(cycle//m), row)
        if cycle == n:
            require(n == m, row)
        number += 1
    require(number == 1518, number)


def braking():
    keys = 'cases wrong silent silent_wrong cut'
    expected = {
        'same': [(8030,46,0,0,0)]+[(8030,0,0,0,0)]*3,
        'mix': [(494792,1518,45242,360,0), (494792,360,44794,360,0),
                (494792,360,42194,360,0), (494792,360,44794,360,0)],
        'match': [(96360,96360,11208,11208,0)]*3+
                 [(96360,11208,14722,11208,0), (96360,96360,11208,11208,0),
                  (96360,11208,14722,11208,0)]
    }
    for group, targets in expected.items():
        for mode, target in zip(brake.MODES+brake.EXTRA, targets):
            require(totals('braking', keys, group=group, mode=mode) == target,
                    (mode, group))
    for k, amount in [('bend',655368), ('now',1830760)]:
        require(totals('braking', 'strokes_held', group='mix', mode=k) == (amount,), k)


def delays():
    expected = dict(plain=(356604,288076,2410,66346,228,0,0,0),
                    bend=(356604,356604,0,0,0,0,0,0),
                    now=(356604,352866,4,3734,0,0,0,0),
                    bundle=(356604,348680,7890,76,42,8242,7924,0),
                    pin=(13636,0,0,13636,0,0,0,0))
    fields = 'cases exact wrong_delay outside both silent wrong_silent cut'
    for mode, target in expected.items():
        require(totals('delay', fields, drive=mode) == target, mode)
    main = [r for r in rows('delay') if r['drive'] == 'bend']
    require(max(int(r['max_clear']) for r in main) == 20, main)
    # Direct intervention: one reversed beam sample amid an otherwise
    # unchanged sequence. A prerecorded board receives no such reversal.
    for depth in range(1, 5):
        for d in range(depth+1):
            for j in range(depth+1):
                intended = delay.response(depth, (d,j))
                observed = 0
                for time in range(depth+1):
                    for index, gap in enumerate((d,j)):
                        original = (time-gap) % 2
                        forced = original ^ (time == gap)
                        if forced != original:
                            observed |= 1 << (index*(depth+1)+time)
                require(observed == intended, (depth, d, j))


def cases():
    fields = 'cases recordings distinct shared_tapes fixed_hits shared_hits trials'
    require(totals('exposure', fields) == (19200,2193000,2191996,1004,19272,612000,612000),
            'fifth experiment')
    by_k = defaultdict(Counter)
    for r in rows('replays'):
        k, n, depth = int(r['k']), len(r['x']), len(r['history'])
        tags = [tuple(map(int, a.split('/'))) for a in r['matching'].split()]
        lags = sorted(j for _, j in tags)
        require(all(v-u >= n for u,v in zip(lags, lags[1:])), r)
        require(len(tags) == int(r['largest']) <= 1+depth//n, r)
        require(len(set(i for i,_ in tags)) == len(tags), r)
        require(int(r['common']) == int(r['choices']) == 2**k, r)
        by_k[k][len(tags)] += 1
    for k in range(8):
        require(by_k[k] == (Counter({1:2400}) if k < 2 else Counter({1:2388,2:12})), k)
    for k, slot in [('00',0), ('01',1), ('10',8), ('11',0)]:
        live, _ = replay.operate('01','010',0,k,tape=('0100110','01'))
        require(live == slot, (k, slot))


def main():
    if not __debug__:
        raise RuntimeError('Run Python with normal assertions')
    files = check_files()
    checked = set()
    print('Local inventory verified. Rebuilding in memory.', flush=True)
    for fn, check in [(cam.sweep, original), (orbits.sweep, shapes),
                      (brake.sweep, braking), (delay.sweep, delays),
                      (replay.sweep, cases)]:
        reconstruct(fn, checked)
        check()
    require(checked == {f for f in files if f.endswith('.csv')} and len(checked) == 32,
            len(checked))
    for name, content in draw.figures().items():
        require(content.encode('utf-8') == (ROOT/name).read_bytes(), name)
    print('Two diagrams match. Starting independent event audits.', flush=True)
    print('Initial cams, mixed wheels, and mimics:',
          audit_motion.independently_check(), flush=True)
    print('Delay experiments and single-contact controls:',
          audit_delay.delay_audit(), flush=True)
    print('Replay conditions, recordings, trials per control, overlaps:',
          audit_replay.replay_audit(True), flush=True)
    require(check_files() == files, 'changed input')
    print('PASS: five experiments, 32 byte-identical tables and two diagrams.')


if __name__ == '__main__':
    main()
