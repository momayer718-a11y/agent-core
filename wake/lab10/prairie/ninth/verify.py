"""Single-process, offline, no file writes. Run: python3.14 -B verify.py"""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Use the ordinary interpreter without optimization flags.')

from collections import Counter
from pathlib import Path
import re

import audit
import audit_family
import audit_motion
import family
import figure
import first
import motion
import ring
import second
import transient

from audit import check


ROOT = Path(__file__).resolve().parent


def exact(name, value):
    check((ROOT/name).read_bytes() == value.encode('utf-8'), ('bytes', name))


def confirm(tables):
    for name, header, rows in tables:
        exact(name+'.csv', ring.render(header, rows))
        print(name, len(rows), flush=True)
    return [data for _, _, data in tables]


def first_two():
    pool, old, miss = confirm(first.sweep())
    check([sum(z) for z in list(zip(*pool))[2:]] ==
          [2800818, 39079, 62898, 3160, 332348, 65228], 'pool')
    check(Counter((r[14], r[16]) for r in miss) ==
          {(0, 0): 699, (0, 1): 47, (1, 1): 7}, 'first response')
    check(sum(r[9] for r in miss if r[14]) == 474, 'first weighted')
    check(sum(r[24] == 3 for r in miss) == 6 and
          sum(r[26] == 3 for r in miss) == 192, 'one-channel omissions')
    for r in miss:
        n, d, a, x = r[:4]
        delay = d+1-a
        check(bool(r[14]) == (x == 2*a-1 and n == 4*d+2-2*delay), r)
        check(r[18] > 0 and (r[19] < 0) == (r[20] < 0) == bool(r[14]), r)
    pool, old, miss = confirm(second.sweep())
    check([sum(z) for z in list(zip(*pool))[2:]] ==
          [1677014, 92907, 219093, 96048, 659, 117728, 0, 0, 0, 4658,
           403246, 85056], 'second pool')
    check(Counter(r[16] for r in miss) == {0: 977, 1: 10, 2: 2, 4: 4}, 'second')
    check([sum(r[11] for r in miss if r[16] == j) for j in range(5)] ==
          [83810, 894, 176, 0, 176], 'second weights')
    check(Counter(r[32] for r in miss) == {0: 978, 3: 11, 4: 4}
          and Counter(r[33] for r in miss) == {0: 770, 3: 216, 4: 7}, 'partial')
    switches = [r for r in miss if r[16] == 4]
    check(all(r[:2] == (14, 6) and r[25:32] == (-1, 11, 11, 11, 77, 77, 0)
              for r in switches), switches)
    second.tests.cache_clear()
    print('Independent founder and fault audit', flush=True)
    check(audit.rebuild(2) == (3160, 65228, 753), 'first audit')
    check(audit.rebuild(3) == (4658, 85056, 993), 'second audit')
    audit.life.cache_clear()


def third():
    data, cuts, moved, later = confirm(family.sweep())
    check(len({r[:2] for r in data}) == 23 and
          len({r[:4] for r in cuts}) == 599 and
          len({r[:4] for r in data if r[12] and not r[13]}) == 425, 'family size')
    check(Counter((r[10], *r[13:]) for r in data) ==
          {(0, 0, 0, 0): 49333, (12, 1, 1, 1): 52, (12, 1, 0, 0): 28,
           (3, 0, 0, 0): 801, (3, 1, 0, 0): 166, (3, 1, 1, 0): 166}, 'timing')
    check(all(r[6] > 0 and r[8] > 0 and r[9] == -1 and r[10] > 0 for r in cuts)
          and sum(r[7] < 0 for r in cuts) == 174, 'cut tests')
    check(Counter(r[11] for r in moved if not r[8]) ==
          {3: 7648, 12: 268, 0: 14114}, 'transplants')
    check(sum(r[9] and r[11] for r in later) == 1133 and
          not any(r[12] for r in later), 'second challenge')
    case = (11, 5, 1, 8, 51, 8)
    check(any(r[:6] == case and r[6] == 15 and r[9] and r[10] == 19
              for r in moved), 'timing example')
    check(any(r[:6] == case and r[6] == 122 and r[9] and r[11] for r in later),
          'reverse example')
    print('Independent age reconstruction', audit_family.verify_family(), flush=True)


def examples(rows):
    for name in ('normal', 'miss', 'remove', 'reset', 'far', 'no_burst'):
        lines = {r[1]: r for r in rows if r[0] == name}
        state = audit_motion.origin(6, 15 if name == 'far' else 9)
        k = 0 if name == 'no_burst' else 3
        seen = 0
        for t in range(1, max(lines)+1):
            skip = name != 'normal' and seen == 2
            state, hits = audit_motion.advance(state, k, skip)
            if hits & 2:
                seen += 1
                if seen == 3:
                    now, stop, car, balls = state
                    if name == 'remove':
                        state = now, stop, car, balls[:2]
                    if name == 'reset':
                        state = now, stop, car, (*balls[:2], (car-18, 0, 0))
            if hits:
                check(t in lines, (name, t))
            if t not in lines:
                continue
            ttl, balls = audit_motion.relative(state)
            data = list(balls)+[('', '', '')]*(3-len(balls))
            values = tuple(v for x, b, _ in data for v in (x, b))
            check(lines[t] == (name, t, hits, hits & ~2 if skip else hits, ttl,
                               *values, data[1][2], data[2][2]), lines[t])
    rows_by_time = {(r[0], r[1]): r for r in rows}
    check(rows_by_time['far', 99][4:] == rows_by_time['reset', 99][4:], 'paired')
    check(rows_by_time['remove', 116][4] == 0, 'necessary')


def continuous():
    ordinary, slip = confirm(motion.sweep())
    seeds, trials = confirm(transient.sweep())
    check([r[1:] for r in seeds if not r[0]] == ordinary, 'same origins')
    check([r[1:20] for r in trials if not r[0]] == slip, 'same omissions')
    check(all(r[13] == r[15] == 3 and r[17] == 0 for r in slip), 'uniform controls')
    for k in range(5):
        rows = [r for r in trials if r[0] == k]
        check(len(rows) == 100 and all(r[18] == 0 for r in rows), k)
        check((sum(r[9] == 0 for r in rows), sum(r[9] == 3 for r in rows),
               sum(r[9] == 7 for r in rows), sum(r[9] == 5 for r in rows),
               sum(r[19] for r in rows)) ==
              [(0, 64, 8, 28, 0), (1, 56, 7, 36, 8), (3, 48, 6, 43, 15),
               (6, 40, 5, 49, 21), (10, 32, 4, 54, 26)][k], k)
    strict = [r for r in trials if r[19]]
    check(sum(r[21] for r in strict) == 10 and sum(r[24] for r in strict) == 10,
          'deadline and ordered gaps')
    origin, fault, summary = audit_motion.audit_motion()
    check(origin == seeds and fault == trials, 'absolute-coordinate mismatch')
    print('Independent crossing audit', summary, flush=True)
    rows = figure.example()
    confirm([('example', figure.HEADER, rows)])
    examples(rows)
    exact('rescue.svg', figure.chart(rows, trials))


def main():
    first_two()
    third()
    continuous()
    for md in ROOT.glob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', md.read_text(encoding='utf-8')):
            check(link == Path(link).name and (ROOT/link).is_file(), (md.name, link))
    print('PASS: 5 experiments, 15 tables, 1 diagram, independent checks')


if __name__ == '__main__':
    main()
