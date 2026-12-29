"""Run with python3.14 -B verify.py. No network, writes or extra packages."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError('Re-run without optimization')

import cross
import figure
import late
import mechanisms
import prior
import switches
import witness

ROOT = Path(__file__).resolve().parent


def replay(name, program):
    print('checking', name, flush=True)
    with redirect_stdout(StringIO()) as buf:
        program()
    data = buf.getvalue().encode('utf-8')
    assert data == (ROOT / name).read_bytes(), name
    return data.decode().splitlines()


def census():
    lines = replay('switches.txt', switches.main)
    rows = [s.split() for s in lines if s[0].isdigit()]
    keep = [r for r in rows if int(r[5])]
    assert len(rows) == 2048 and len(keep) == 1740
    assert sum(int(r[4]) for r in rows) == 11856
    assert sum(2 << int(r[1]) for r in rows) == 261120
    def add(cells):
        return [sum(int(r[j]) for r in cells) for j in (5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16)]
    assert add(keep) == [108208, 12050, 1522, 12050, 0, 10046, 38204, 8484, 28956, 9248, 22696]
    assert add([r for r in keep if r[2] == '1']) == [7144] + [0] * 10
    assert add([r for r in keep if r[3] == '1'])[:6] == [12240, 1056, 646, 1056, 0, 1056]
    for n in range(2, 9):
        lengths = {r[0]: len(r[11].split(',')) for r in keep if int(r[1]) == n and r[11] != '-'}
        assert max(lengths.values()) == (1 << n) - 1
        assert [k for k, v in lengths.items() if v == max(lengths.values())] == ['0312', '3021']


def unknown():
    lines = replay('prior.txt', prior.main)
    rows = [line.split() for line in lines[1:]]
    assert len(rows) == 3480
    for pair, totals in [('0', [0, 0, 64, 60]), ('1', [516, 218, 530, 252])]:
        items = [r for r in rows if r[2] == pair]
        assert [sum(r[i] == '1' for r in items) for i in (6, 7)] + [
            sum(int(r[i]) > 0 for r in items) for i in (6, 7)] == totals
    main = [r for r in rows if r[2] == '0']
    assert Counter(r[8] for r in main) == {'-': 1680, 'A': 18, 'B': 2, 'AB': 36, 'BA': 4}
    assert [sum(r[i] != '0' for r in main) for i in (9, 10, 12, 13)] == [18, 2, 48, 46]


def observers():
    lines = replay('late.txt', late.main)
    rows = [s.split() for s in lines if s[0].isdigit()]
    assert len(rows) == 64
    assert [sum(int(r[i]) for r in rows) for i in (2, 3, 5)] == [1514, 4, 40]
    assert sum(int(r[5]) > 0 for r in rows) == 18
    assert {r[0] for r in rows if int(r[3])} == {'0311', '2100', '2203', '3321'}
    assert [sum(any(c in subset for c in r[-1]) for r in rows)
            for subset in ('TCR', 'CR', 'R')] == [60, 36, 2]
    assert Counter(''.join(r[-1] for r in rows)) == {'.': 1416, 'T': 276, 'C': 220, 'R': 8}
    assert [(r[0], r[1]) for r in rows if 'R' in r[-1]] == [('2213', '6'), ('3100', '6')]
    assert 'case R 2213 6 BA' in lines


def local_laws():
    lines = replay('mechanisms.txt', mechanisms.main)
    assert lines[:17] == (ROOT / 'prefix.txt').read_text().splitlines()
    assert sum(2 * int(s.split()[2]) for s in lines if s[0].isdigit()) == 196576
    # Check directly, by complete single-cell trajectories, the two displayed
    # responses from every possible six-cell start. Check every late phase.
    table = switches.machine((2, 2, 1, 3), 6)
    for w, x, cycle, window in [('AABABB', 45, 'AABAAAAAAABAAABA', {5, 6}),
                                ('ABAABB', 59, 'AAAABAAAAAAABA', {4})]:
        assert {switches.drive(table, p, w * 15)[0] for p in range(64)} == {x}
        assert switches.drive(table, x, 'BA' * (len(cycle) // 2)) == (x, cycle)
        assert {(cycle * 4)[j:j + 28].count('B') for j in range(len(cycle))} == window
    replay('cross.txt', cross.main)
    replay('witness.txt', witness.main)
    replay('readout.svg', figure.main)
    ElementTree.parse(ROOT / 'readout.svg')


if __name__ == '__main__':
    census()
    unknown()
    observers()
    local_laws()
    print('OK')
