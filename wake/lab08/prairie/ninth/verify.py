"""Offline, read-only verification of the synthetic study in this directory."""
import sys

if not __debug__:
    raise SystemExit('Run without optimization so that checks remain active.')
sys.dont_write_bytecode = True

from collections import Counter
from csv import DictReader
from io import StringIO
from pathlib import Path
import re
from xml.etree import ElementTree

import certify
import distance
import figures
import joint
import literal
import patterns
import sand
import sight
import sightcheck


BASE = Path(__file__).resolve().parent


def same(name, expected):
    if (BASE/name).read_bytes() != expected.encode('utf-8'):
        raise ValueError('recomputed content differs in '+name)


def read(name):
    return (BASE/name).read_text(encoding='utf-8')


def rows(name, data):
    same(name, sand.csv_text(read(name).splitlines()[0], data))


def first():
    census = sand.census()
    for name, data in census.items():
        same(name, data)
    direct, examples = literal.check_first()
    rows('census.csv', direct)
    rows('first.csv', examples)
    totals = Counter()
    for record in DictReader(StringIO(census['census.csv'])):
        totals.update({k: int(v) for k, v in record.items()})
    assert totals['total'] == 8122506 and totals['unbroken'] == 1194570
    assert totals['gap'] == 6927936 and totals['restored'] == 1209774
    assert totals['relapse'] == 841432 and totals['ever'] == 2051206
    assert totals['strict'] == 198776 and totals['also_cleared'] == 1010998
    assert totals['only_cleared'] == totals['also_punctual'] == totals['touch0'] == 0
    assert totals['keep_only'] == totals['shift_only'] == 173192
    assert totals['touch1'] == 82760 and totals['touch2'] == 116016
    assert len(direct) == 9 and len(examples) == 84


def verify():
    # Check the optimization certificate directly before rebuilding it.
    checked = certify.check(read('certificate.csv'), read('range.csv'))
    assert len(checked) == 4 and all(t[3:] == (7016, 0) for t in checked)
    print('Independent rational certificates OK', flush=True)
    first()
    print('1  Calendar replay, all 9 cells and 84 first examples OK', flush=True)

    same('distance.csv', distance.distances())
    same('replay.csv', literal.replay_table())
    assert distance.counts(1) == (8256, 14**8, 186624, 1376)
    print('2  Both denominators, 19 radii, chronological checks OK', flush=True)

    same('sight.csv', sight.six())
    rows('sight.csv', sightcheck.audit())
    same('levels.csv', sight.levels())
    print('3  Detour budgets, shared ties and independent propagation OK', flush=True)

    joint_files = joint.laws()
    for name, data in joint_files.items():
        same(name, data)
    print('4  Three stationary laws and every omitted position OK', flush=True)

    last = patterns.results()
    for name, data in last.items():
        same(name, data)
    print('5  Four exact optima regenerated; 4140 patterns and 7016 rows per solution OK',
          flush=True)

    for name, data in figures.figures(joint_files['bounds.csv'], last['range.csv']).items():
        same(name, data)
        root = ElementTree.fromstring(data)
        assert all(e.tag.split('}')[-1] in ('svg', 'g', 'title', 'rect', 'path',
                                            'text', 'line', 'circle') for e in root.iter())
    for name in ('PLAN', 'PIVOT', 'DISTANCE', 'SIGHT', 'SEVEN', 'BLIND', 'CHECKS', 'REPORT'):
        for link in re.findall(r'\]\(([^)]+)\)', read(name+'.md')):
            assert Path(link).name == link and (BASE/link).is_file(), (name, link)
    print('PASS  11 data files and 2 diagrams reproduced byte for byte; local links OK')


if __name__ == '__main__':
    verify()
