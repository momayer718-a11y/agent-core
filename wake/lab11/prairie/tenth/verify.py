"""Exact, offline, read-only verification. Run with python3.14 -B verify.py."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError('Assertions must be enabled')

import rail
import repeat
import rotated
import alternative
import audit
import mechanism
import figure

ROOT = Path(__file__).resolve().parent


def replay(filename, *calls):
    print('checking', filename, flush=True)
    with redirect_stdout(StringIO()) as buf:
        for call in calls:
            call()
    result = buf.getvalue().encode('utf-8')
    assert result == (ROOT / filename).read_bytes(), filename
    return [s.split() for s in result.decode().splitlines()]


def totals(rows, start):
    body = [r for r in rows if r[0].isdigit()]
    return [sum(int(row[j]) for row in body) for j in range(start, len(rows[0]))]


def check_first():
    baseline = replay('rail.txt', rail.main)
    assert totals(baseline, 2) == [
        348160, 31116, 497988, 362712, 90708, 26894, 1398, 1554, 14722, 2476,
        5070, 7176, 4594, 100, 4792, 168, 2116, 0, 0, 100, 0]
    assert sum(1 for r in baseline if r[0].isdigit()) == 256
    rows = replay('repeat.txt', repeat.main)
    d = [r for r in rows if r[0] == 'D' and r[1] != 'second']
    count = Counter()
    for _, second, result, length, mu, number in d:
        count[second, result] += int(number)
    assert count == {('equal', 'cycle'): 4520, ('equal', 'back'): 272,
                     ('faster', 'back'): 100, ('slower', 'back'): 100,
                     ('slower', 'visible'): 68, ('back', 'back'): 2116}
    fast = [r for r in rows if r[0] == 'A' and r[1].isdigit()]
    assert len(fast) == 100 and all(r[1] == '6' and 12 <= int(r[4]) <= 16 for r in fast)
    assert all(r[9] == 'back' and r[13:15] == ['fast', '0'] for r in fast)
    assert Counter(r[12] for r in fast) == {'fast': 40, 'fast,fast': 60}
    assert Counter(len(r[11].split(',')) for r in fast) == {2: 88, 3: 12}
    for r in fast:
        costs = list(map(int, r[11].split(',')))
        assert len(costs) == 2 or costs[2] > costs[0]
        assert r[15] == r[16] and int(r[15]) & ~int(r[17]) == 0
        assert int(r[20]).bit_count() == 1 and int(r[20]) & int(r[19])
        remote = any(int(s) & int(r[19]) == 0 for s in r[22].split(','))
        assert remote == (r[21] == 'fast')
    assert Counter(r[21] for r in fast) == {'fast': 40, 'back': 48, 'slow': 12}
    frozen = Counter(item.split('=')[1] for r in fast for item in r[23].split(','))
    assert frozen == {'path': 112, 'fast': 100, 'reset': 60, 'back': 48, 'slow': 12}
    assert all(r[2] == '100101' for r in fast if '=reset' in r[23])


def check_turns():
    rows = replay('rotated.txt', rotated.main)
    assert totals(rows, 3) == [
        943488, 400558, 166198, 376732, 167616, 5122208, 3220846, 1283450, 158846,
        127800, 26288, 304978, 5254, 89088, 210636, 134028, 15844, 140968,
        12926, 35568, 5330, 4384, 13826, 3650, 9286, 2196, 574, 34, 2082, 730, 0, 0]
    assert sum(1 for r in rows if r[0].isdigit()) == 384
    examples = [r for r in rows if r[0] == 'case']
    remote = next(r for r in examples if r[2] == 'remote_time')
    raw = next(r for r in examples if r[2] == 'raw_time')
    assert remote[1:13] == '5 remote_time 20021111 000000 1 64 1 1 11 8 11 8'.split()
    assert raw[1:13] == '4 raw_time 200211 101010 1 255 0 4 5 10 15 10'.split()
    replay('audit.txt', audit.straight, audit.rotated)


def check_mechanisms():
    rows = replay('mechanism.txt', mechanism.main)
    family = [r for r in rows if r[0] == 'family']
    assert [int(r[1]) for r in family] == list(range(3, 65))
    arms = {r[1]: int(r[3]) for r in rows if r[0] == 'arm'}
    assert arms == {'no_cut': 11, 'experienced': 8, 'inhibit_3': 11,
                    'transplant_3': 8, 'crop_after_3': 8}
    t = alternative.Board(4, (1, 0) * 3, alternative.plug(4, (2, 0, 0, 2, 1, 1)))
    x, y, cut = 255, 199, 5
    p, z, exposed, keep = t.screen(x)
    assert p == 4
    for r in rows:
        if r[0] not in ('flip', 'bit'):
            continue
        if r[0] == 'flip':
            start = int(r[1])
            out, end, path, _ = t.trip(start, cut)
            assert out == alternative.OUT and end == int(r[2]) == 37
            assert [s // 3 for s in path] == [int(h[0]) for h in r[4:]]
            assert ((z ^ end) & keep) ^ x == y
        else:
            i, label, state = int(r[1]), r[2], int(r[3])
            assert state == ((x if label == 'put' else y) ^ t.bit[i])
            assert not (state ^ x) & ~keep
            out, end, path, _ = t.trip(state, cut)
            assert out == (alternative.OUT if r[4] == 'ok' else alternative.HOME)
            assert len(path) == int(r[5])
            assert [path == t.trip(u, cut)[2] for u in (y, x)] == [bool(int(v)) for v in r[6:8]]
            assert bool(int(r[8])) == (out == alternative.OUT and not (z ^ end) & exposed)
    replay('readout.svg', figure.main)
    ElementTree.parse(ROOT / 'readout.svg')


if __name__ == '__main__':
    check_first()
    check_turns()
    check_mechanisms()
    print('OK')
