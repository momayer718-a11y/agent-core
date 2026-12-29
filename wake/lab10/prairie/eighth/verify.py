"""Offline, single-process, read-only check. Run with python3.14 -B verify.py."""
import sys
sys.dont_write_bytecode = True

import re
from collections import Counter
from pathlib import Path

import audit
import audit_cover
import audit_loss
import cover
import examples
import fading
import pair
import removal
import single
from audit import check


ROOT = Path(__file__).resolve().parent


def identical(name, text):
    check((ROOT/name).read_bytes() == text.encode('utf-8'), ('byte mismatch', name))


def compare(name, rows, header):
    identical(name+'.csv', single.render(rows, header))
    print(name, len(rows), flush=True)


def registered_runs():
    rows = list(single.rows())
    compare('single', rows, single.HEADER)
    residual = [r for r in rows if r[6] and r[8] > r[1]+r[6]]
    check((len(residual), sum(r[6] for r in residual)) == (26, 107), 'residual brake')
    starts, phases = pair.sweep()
    compare('pair', starts, pair.PAIR)
    compare('phase', phases, pair.PHASE)
    check(sum(r[-1] for r in starts if r[3] > r[1]) == 539, 'delayed meeting')
    check(Counter((r[0] > 2*r[1], bool(r[4]), bool(r[6])) for r in starts) ==
          {(True, False, False): 55303, (True, True, False): 21640,
           (True, True, True): 749, (False, False, False): 46,
           (False, True, False): 423, (False, True, True): 58}, 'pair split')
    check(sum(r[-3] < 0 for r in phases) == 595, 'two free')
    starts, phases = fading.sweep()
    compare('fade', starts, fading.FADE)
    compare('trial', phases, fading.TRIAL)
    check(sum(4*d+4 < n <= 5*d and d % 2 == 0 for n, d, *_ in starts) == 1295,
          'target family')
    check(Counter((bool(r[8]), r[12], r[13]) for r in starts if r[6]) ==
          {(False, 0, 0): 83, (False, 1, 0): 78, (False, 1, 1): 55,
           (True, 1, 0): 43, (True, 1, 1): 20}, 'fade split')


def removal_results():
    tables = removal.sweep()
    for t in tables:
        compare(*t)
    pool, groups, low, high = [t[1] for t in tables]
    for k, expected in [(3, (382459, 5836, 65, 9414, 1356874)),
                        (4, (2800818, 39079, 413, 62898, 9715666))]:
        check(tuple(sum(r[i] for r in pool if r[2] == k)
                    for i in (3, 6, 8, 9, 10)) == expected, k)
    check(sum(r[12] > 0 for r in groups) == 174 and
          sum(r[13] > 0 for r in groups) == 64 and
          all(r[10] > r[12] and 4*r[13] <= r[10] for r in groups) and
          any(r[13] == 12 and r[10] == 48 for r in groups), 'history fractions')
    check(Counter((bool(r[8]), bool(r[11]), bool(r[13])) for r in low+high) ==
          {(False, False, False): 8716, (False, True, False): 698,
           (True, False, False): 54182, (True, True, False): 5556,
           (True, True, True): 3160}, 'loss split')
    live = [removal.Outcome(*r[10:]) for r in low+high if r[13]]
    check(all(r.slow == 1 and not r.slow_cycle and r.roll and not r.old_active
              and r.new_mask == 3 and r.phase_old_delete_live == r.period
              and not r.entry_delete_live and not r.phase_delete_live for r in live),
          'role reversal')
    check((sum(r.period for r in live), sum(r.period for r in live if r.strict))
          == (332348, 143448), 'phase totals')
    check(Counter((r.entry_off_live > 0, r.phase_off_live > 0) for r in live)
          == {(True, True): 1056, (False, True): 996, (False, False): 1108},
          'later reversals')
    s = (2, ((5, 1), (3, 0), (5, 0)))
    u = fading.fly(8, 2, s)
    check([(i, j) for i, phase in enumerate(u.cycle()) for j in (2, 4, 6)
           if fading.fly(8, 2, phase, j).length()]
          == [(0, 6), (3, 6), (6, 6), (9, 6)], 'eight-cell exception')
    check(all(not fading.fly(8, 2, s, j).length() for j in (2, 4, 6)), 'entry')
    removal.probe.cache_clear()
    removal.drop_old.cache_clear()


def coverage_results():
    tables = cover.sweep()
    for t in tables:
        compare(*t)
    rows, tails = [t[1] for t in tables]
    check(all((r[7] & r[8] == r[8]) == bool(r[12]) for r in rows), 'coverage')
    check(sum(bool(r[11]) for r in rows) == 3386, 'partial')
    check(min(r[7].bit_count() for r in rows if r[12]) == 4, 'minimum')
    failures = [r for r in rows if r[12] and r[15] < r[9]*r[7].bit_count()]
    check(len(failures) == 7 and all(r[:2] == (20, 8) for r in failures),
          'single inhibition')
    check(all(not r[4] or (r[8], r[9], r[10]) == (1, 0, r[2].bit_count())
              for r in tails), 'covered return')


def main():
    registered_runs()
    removal_results()
    coverage_results()
    rows = examples.traces()
    compare('examples', rows, examples.HEADER)
    identical('contacts.svg', examples.graphic(rows))
    for md in ROOT.glob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', md.read_text(encoding='utf-8')):
            check(Path(link).name == link and (ROOT/link).is_file(), (md.name, link))
    print('Independent absolute-position checks', flush=True)
    print(audit.audit_one(), flush=True)
    print(audit.audit_two(False), flush=True)
    print(audit.audit_two(True), flush=True)
    print(audit_loss.audit_removal(), flush=True)
    audit_loss.life.cache_clear()
    audit_loss.cuts.cache_clear()
    print(audit_cover.audit_all(), flush=True)
    print('PASS: five experiments, all 12 tables and the figure', flush=True)


if __name__ == '__main__':
    main()
