"""Offline verification. Run python3.14 -B verify.py in this directory alone."""
import csv
import hashlib
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

if not __debug__:
    raise RuntimeError('run with assertions enabled')
sys.dont_write_bytecode = True

import audit
import contact_check
import events
import guard
import launch
import ledger
import opening
import pair
import reconcile
import threshold
import timing

HERE = Path(__file__).resolve().parent


def rows(filename, header):
    with (HERE/filename).open(encoding='utf-8', newline='') as src:
        labels, *data = csv.reader(src)
    assert labels == list(header) and data
    assert all(len(r) == len(labels) for r in data)
    return data


def exact(actual, expected):
    assert actual == [[str(v) for v in r] for r in expected]


def numeric(actual, expected, text):
    for a, b in zip(actual, expected, strict=True):
        for i, (v, w) in enumerate(zip(a, b, strict=True)):
            if i in text:
                assert v == str(w)
            else:
                reconcile.compare(v, w, 1.1e-9)


def science():
    first = rows('launch.csv', launch.HEADER)
    locks = rows('lock.csv', ('s8', 'g16', 'e33', 'y33', 'E33'))
    exact(first, launch.rows())
    audit.launch_rows(first, locks)
    cuts = rows('cut.csv', ('cycle', 'pieces', 's_left', 's_right', 'x_left',
                            'x_right', 'stride_left', 'stride_right', 'upper_u'))
    audit.cuts(cuts)
    late = audit.launch_theorems()
    assert threshold.thresholds() == (audit.SHORT, audit.SHORT+1, audit.LONG,
                                      audit.LONG+1, audit.LATE, 148)
    assert threshold.patch()[0] == 4
    print('Launch: 1536 rows with controls, 221 locks, 35 cut intervals, split', len(late)+1)

    checks = rows('checks.csv', ('check', 'e', 'y', 'd', 'left_q', 'right_q', 'lower'))
    signs = list(opening.checks())
    assert len(signs) == 72 and all(r[-1] > 0 for r in signs)
    exact(checks, ((*r[:-1], f'{float(r[-1]):.12f}') for r in signs))
    assert opening.limits() == (167054084293475300, 167054084293475301)
    opening.recovery()
    moments = rows('timing.csv', ('d100', 'phi100000', 'within_two', 'min_slack', 'max_slack'))
    assert min(timing.signs()) > 0
    numeric(moments, timing.phases(), (0, 1, 2))
    audit.response(moments)
    n = audit.bernstein()
    assert n == 104
    print('Closure and replay: 72 + 32 interval tests,', n, 'independent Bernstein checks')

    shocks = rows('events.csv', events.HEADER)
    costs = rows('balance.csv', ledger.HEAD)
    matched = rows('pair.csv', pair.HEADER)
    numeric(shocks, events.sample(), (0, 1))
    numeric(costs, ledger.balances(), (0, 1))
    numeric(matched, pair.pairs(120), range(9))
    reconcile.tables(shocks, matched)
    reconcile.accounts(costs, shocks)
    print('Events: 18 separating impulses, 12 balance rows, 100 matched windows')

    leaves = rows('cover.csv', guard.HEADER)
    exact(leaves, guard.certificate())
    hits = contact_check.inspect(leaves)
    assert hits == {'none': 1865, 'hit': 8992, 'both': 553}
    print('Cold control:', len(leaves), 'cover leaves,', sum(hits.values()), 'root brackets')


def integrity():
    filelist = {}
    for line in (HERE/'SHA256.txt').read_text(encoding='ascii').splitlines():
        value, name = line.split('  ')
        assert Path(name).name == name and name not in filelist
        path = HERE/name
        assert path.is_file() and not path.is_symlink()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == value, name
        filelist[name] = value
    assert {'REPORT.md', 'verify.py', 'PLAN.md', 'PIVOT.md'} <= filelist.keys()
    assert len(filelist) == 34 and 'SHA256.txt' not in filelist
    targets = set(filelist) | {'SHA256.txt'}
    for name in filelist:
        if name.endswith('.md'):
            text = (HERE/name).read_text(encoding='utf-8')
            for link in re.findall(r'\]\(([^)]+)\)', text):
                assert link.split('#')[0] in targets, (name, link)
    return filelist


def figures():
    import draw
    for name, contents in draw.figures().items():
        data = (HERE/name).read_text(encoding='utf-8')
        assert data == contents, name
        root = ElementTree.fromstring(data)
        assert root.tag.endswith('}svg')
        assert all(i.tag.split('}')[-1] in
                   ('svg', 'path', 'rect', 'text', 'circle', 'line', 'title', 'desc', 'g')
                   for i in root.iter())


if __name__ == '__main__':
    manifest = integrity()
    science()
    figures()
    assert manifest == integrity()
    print('PASS', len(manifest), 'files plus SHA256.txt')
