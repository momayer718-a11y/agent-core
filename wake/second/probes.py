"""Counterexamples on synthetic fields and documents. No visitor reports as inputs."""
from itertools import product, accumulate
from collections import Counter
from pathlib import Path
import hashlib
import json
import runpy
import sys


def at_start(d, path):
    pressure = Counter(accumulate(path))
    return 20 - 2 * d + 3 * min(4, pressure[0]) + min(4, pressure[-1] + pressure[1])


def geometry():
    tested = changed = 0
    for n in range(13):
        for path in product((-1, 1), repeat=n):
            mirror = [-x for x in path]
            for d in range(4, 8):
                tested += 1
                changed += at_start(d, path) != at_start(d, mirror)
    return dict(tested=tested, changed=changed)


def tank():
    def after(p, q):
        # Approach p by one at most, then approach the new slow layer.
        q += (p > q) - (p < q)
        return p + (q > p) - (q < p)
    readings = [sorted({after(p, q) for q in range(13)}) for p in (3, 9)]
    return dict(tested=26, down=readings[0], up=readings[1],
                overlap=sorted(set.intersection(*map(set, readings))))


def pages(design):
    # Explicitly pin the exported synthetic generator and reference reader.
    if hashlib.sha256(design.read_bytes()).hexdigest() != (
            '65af2432c4b879cc9a2a985a55b0d3e4ef13be676317e932d3fc268e141a2268'):
        raise ValueError('Use the registered E3 design')
    context = runpy.run_path(str(design))
    show, reader = context['visible'], context['by_pages']
    out = Counter()
    for domain, independent, label in product((0, 1), repeat=3):
        opening, two = show(domain, 2, independent, 1, label)
        single = show(domain, 1, independent, 1, label)
        assert reader(two) == 2 and reader(single[1]) == 1
        lines = two.splitlines()
        assert lines[-1].startswith('E86 | ')
        missing = '\n'.join(lines[:-2])
        empty = '\n'.join(lines[:-1] + ['本段 0 次'])
        assert (opening, missing) == show(domain, 2, independent, 0, label)
        out['tested'] += 1
        out['missing_pending'] += reader(missing) is None
        out['empty_same_bytes'] += (opening, empty) == single
        out['empty_read_as_one'] += reader(empty) == 1
        out['independent_empty_read_as_one'] += independent and reader(empty) == 1
    return dict(out)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    print('07', json.dumps(geometry(), sort_keys=True))
    print('10', json.dumps(tank(), sort_keys=True))
    path = (Path(sys.argv[1]) if len(sys.argv) > 1 else
            Path(__file__).resolve().parents[1] / 'transfer/second/design.py')
    if path.is_file():
        print('E3', json.dumps(pages(path), sort_keys=True))
    elif len(sys.argv) > 1:
        raise FileNotFoundError(path)
    else:
        print('E3 skipped. Pass the published transfer/second/design.py as argument.')
