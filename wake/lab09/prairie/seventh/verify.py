"""Offline, read-only recomputation of all five tables and independent checks."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Run with assertions enabled.')

from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from time import process_time
from xml.etree import ElementTree
import json
import re

import first
import two
import turn
import boundary
import clockwork
import figures
import audit_first
import audit_two
import audit_turn
import audit_boundary
import audit_clock

ROOT = Path(__file__).resolve().parent
TESTS = [(first, audit_first), (two, audit_two), (turn, audit_turn),
         (boundary, audit_boundary), (clockwork, audit_clock)]
PAGES = ['PLAN', 'PIVOT', 'TURN', 'BOUNDARY', 'CLOCK', 'TIME', 'REPORT', 'DATA']
DRAWINGS = ['two', 'turn', 'clockwork']


def read(name):
    return (ROOT/name).read_text(encoding='utf-8')


def structure():
    names = {p+'.md' for p in PAGES} | {s+'.svg' for s in DRAWINGS}
    names.update(m.__name__+'.json' for m, _ in TESTS)
    names.update(m.__name__+'.py' for test in TESTS for m in test)
    names.update(['figures.py', 'queries.py', 'wiring.py', 'verify.py'])
    for n in sorted(names):
        assert (ROOT/n).is_file() and not (ROOT/n).is_symlink(), n
    for s in PAGES:
        page = read(s+'.md')
        assert page.startswith('# ') and page.endswith('\n'), s
        for target in re.findall(r'\]\(([^)]+)\)', page):
            assert target in names, (s, target)
    for p in DRAWINGS:
        shape = read(p+'.svg')
        assert shape == figures.render(p), p
        allowed = {'svg', 'title', 'desc', 'rect', 'text', 'line', 'circle'}
        for obj in ElementTree.fromstring(shape).iter():
            assert obj.tag.split('}')[-1] in allowed
            assert not any(k.startswith('on') or 'href' in k for k in obj.attrib)
    return len(names)


def evidence(m, audit):
    name = m.__name__
    start = process_time()
    s = read(name+'.json')
    expected = json.loads(s)
    actual = json.dumps(m.run(), separators=(',', ':'))+'\n'
    assert actual == s, 'table mismatch in '+name
    audit.verify(expected)
    print('OK', name, 'recomputed and cross-checked', round(process_time()-start, 2),
          'CPU seconds', flush=True)
    return expected


def claims(a, b, c, d, e):
    # Registered denominators and comparisons, including the failed ones.
    assert (a['distinct_shapes'], len(a['records']), a['dependent']) == (155214, 6832, 1236)
    assert a['decisions'] == {'less': 153462, 'more': 1752}
    assert list(map(F, a['accuracy'])) == [F(221632594039, 435631373100),
                                          F(8061414287, 15841140840)]
    pair = a['paired']
    s, t = map(F, pair['S'])
    assert s-t == F(40, 56133)
    assert (pair['short_diff'], pair['local_diff']) == (498960, 533952)
    assert F(pair['short_diff'], pair['local_diff']) == F(385, 412)
    assert sum(row[-1] for row in pair['rank_counts']) == 5613300
    assert Counter(row[-1] for row in a['frozen']) == {1: 32, 3: 4}
    x, y = pair['example']['traces']
    assert x[1][-1] == y[1][-1] and x[-1][-1] != y[-1][-1]

    assert b['local_equal'] == [True, True] and b['product_equal']
    assert [b['census'][k] for k in ('total', 'local_equal', 'no_shared_shape',
                                     'both', 'both_plus_product')] == [630, 38, 17, 1, 1]
    assert b['passes'][0][:2] == [item['start'] for item in b['examples']]
    for i, rows in enumerate(b['details']):
        assert len(rows) == 280
        for j in range(0, 280, 4):
            h = Counter(row[4] for row in rows[j:j+4])
            assert h == ({0: 2, 4: 2} if i else {2: 4})

    assert (c['boards'], c['pairs'], c['fixed_rank']) == (5040, 52920, [[0, 6864]])
    assert sum(v for k, v in c['prefix_counts']) == 1716 and len(c['prefix_counts']) == 35
    w = c['walk']
    assert F(min(w['raw'].values())*2520, w['den']*w['divisor']) == F(135721, 180180)
    assert len(w['types']) == 8 and sum(w['volume'].values()) == 2520
    assert [r['round'] for r in c['series']] == [0, 1, 2, 3, 6]
    for row in c['series']:
        v = row['readers']
        assert F(v['6']['accuracy']) == 1
        assert F(v['1']['accuracy']) == (1+F(27197, 12972960)**row['round'])/2
    at_three = F(c['series'][3]['readers']['5']['accuracy'])
    assert at_three == F(166417617154739329988881589, 332834884856624037888000000)
    assert F(1, 2) < at_three < F(501, 1000)

    assert (d['boards'], d['pairs']) == (135135, 2837835)
    assert F(d['walk']['outside']) == F(26846669, 347837490)
    assert [r['round'] for r in d['series']] == [0, 1, 2, 3, 6]
    assert F(d['series'][1]['accuracy']) > F(1, 2)
    assert F(d['series'][3]['accuracy']) > at_three
    assert all(i+j == 1 for _, _, i, j in d['controls']['flip'])

    assert (e['boards'], e['pairs']) == (5040, 52920)
    assert e['meeting'] == [[0, 4], [2, 45]]
    assert e['replay']['mean'] == 36
    assert [z['t'] for z in e['clocks']['series']] == [0, 1, 2, 6, 36, 128]
    last = e['clocks']['series'][-1]
    assert F(last['action']) == 1
    assert F(1, 2) < F(last['uncertain']) < F(last['proposal']) < F(500001, 1000000)
    z = e['replay']['rows'][-1]
    assert z['t'] == 128 and F(99563529, 100000000) < F(z['both'], z['den']) < F(99563530, 100000000)
    assert e['example']['eighth'] == [[9, [2, 0, 3, 4, 5, 6, 1]], [8, [0, 2, 3, 4, 5, 6, 1]]]


def main():
    n = structure()
    print('OK', n, 'files, links and static diagrams', flush=True)
    claims(*(evidence(m, a) for m, a in TESTS))
    print('PASS')


if __name__ == '__main__':
    main()
