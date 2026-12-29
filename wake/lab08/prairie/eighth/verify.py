"""Offline, read-only reproduction from this directory alone."""
import sys

if not __debug__:
    raise SystemExit('Run without optimization so that all checks are active.')
sys.dont_write_bytecode = True

import csv
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import arrivals
import bandcheck
import bands
import census
import figures
import points
import turnover

BASE = Path(__file__).resolve().parent


def check(name, expected):
    if (BASE/name).read_bytes() != expected.encode('utf-8'):
        raise ValueError('recomputed content differs in ' + name)


def histogram(name, counts):
    header = (BASE/name).read_text(encoding='utf-8').splitlines()[0]
    check(name, header+'\n'+census.table((*row, n) for row, n in sorted(counts.items())))


def links():
    for doc in BASE.glob('*.md'):
        for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            assert Path(target).name == target and (BASE/target).is_file(), (doc.name, target)
    for name, drawing in figures.figures().items():
        check(name, drawing)
        root = ET.fromstring(drawing)
        assert all(e.tag.split('}')[-1] in
                   ('svg', 'title', 'rect', 'g', 'text', 'circle', 'path') for e in root.iter())


def run():
    links()
    print('Static figures and local links OK', flush=True)
    for name, data in census.census().items():
        check(name, data)
    print('1  All point tables and all subworlds OK', flush=True)

    totals, counts, exits = points.audit()
    histogram('counts.csv', counts)
    histogram('exits.csv', exits)
    assert tuple(map(sum, zip(*totals.values()))) == (72353, 6161987, 209224)
    assert sum(v for (_, k, w, _), v in counts.items() if k) == 56650
    assert sum(v for (_, k, w, _), v in counts.items() if k and w > k) == 6179
    assert sum(v for (_, k, w, _), v in counts.items() if k == 1 and w >= 2) == 5965
    assert sum(v for (_, k, w, _), v in counts.items() if k >= 2) == 13982
    assert sum(v for (_, k, w, _), v in counts.items() if not k and w) == 2408
    assert sum(v for (_, k, w, _), v in counts.items() if not k and w >= 2) == 25
    assert sum(v for (_, k, reset, phase), v in exits.items()
               if k == 1 and reset and phase == '1') == 1973
    check('extreme.csv', points.extremal())
    print('2  Reverse paths, packings, phases and 630 extremal tables OK', flush=True)

    for name, data in bands.enumerate_bands().items():
        check(name, data)
    hist, tested, examples = bandcheck.audit()
    histogram('bands.csv', hist)
    assert tested == 273853 and len(examples) == 1
    assert examples[0][:3] == (3, 8, '11 12 - 11 12 22 12')
    stats = [0]*8
    for (_, _, wide, k, b, l, j), n in hist.items():
        for i, flag in enumerate((k, wide, wide and k, k > l, b < k, j < l, b > j, k != j)):
            stats[i] += n*bool(flag)
    assert stats == [230733, 176640, 157156, 858, 695, 790, 953, 1648]
    print('3  All 273853 layouts, independent paths and colorings OK', flush=True)

    check('traces.csv', turnover.interventions())
    check('means.csv', turnover.means())
    print('4  Fixed lists, exact expectations, all-state residuals and elimination OK', flush=True)

    fresh = arrivals.arrivals()
    check('arrivals.csv', fresh)
    rows = list(csv.DictReader(fresh.splitlines()))
    assert len(rows) == 110
    assert {r['infinite_survival'] for r in rows} == {'0', '3/28', '33/161', '1/3'}
    assert all(r['clipped_survival'] == '0' for r in rows)
    print('5  All 110 pairs, first crossings, ballot counts and short words OK')
    print('PASS  9 data files and 2 figures reproduced byte for byte')


if __name__ == '__main__':
    run()
