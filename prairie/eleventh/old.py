"""Replay the entire outcome-selected discovery table from stage ten."""
import hashlib
import sys
from collections import Counter
from functools import lru_cache
from world import (ROOT, FIELDS, build, event, helpers, outcome, read,
                   return_paths, table, walk)

SOURCE = 'f12abaa1f5f9cc53afd8478016a17bb1f1b914b6027eb97a1e5a9d676d4a5bc9'
HEADER = 'row life seed draw target phase dry wet side born absent alt ' + FIELDS


@lru_cache(maxsize=16)
def original(seed, draw, life):
    s, step = build(seed, draw, life)
    pre, loop = walk(s, step)
    return len(pre), loop, step


def replay(write=False):
    assert hashlib.sha256((ROOT/'route.csv').read_bytes()).hexdigest() == SOURCE
    rows = []
    tally = []
    for n, row in enumerate(read('route.csv'), 1):
        v = {k:int(y) for k,y in row.items()}
        life, seed, draw, t, i, d, w = (v[j] for j in 'life seed draw target phase dry wet'.split())
        pre, loop, step = original(seed, draw, life)
        assert pre == v['start'] and len(loop) == v['period']
        s = loop[i]
        marks = step(s)[1]
        assert marks[v['owner']] == t and marks[1-v['owner']] != t
        x = event(s, step, t, d, w)
        path = None
        available = needed = absent = 0
        for b, j, alt in helpers(step, x, t, d, w):
            available |= 1 << b
            fresh = int(not any(state[3][b] for state in loop))
            if fresh:
                absent |= 1 << b
            result = ('.',)*len(FIELDS.split())
            if alt < 0:
                needed |= 1 << b
                if path is None:
                    path = return_paths(step, x, t, life)
                    assert len(path[2][1]) == v['newperiod']
                result = outcome(step, t, b, path)
            rows.append((n, life, seed, draw, t, i, d, w, b, j, fresh, alt, *result))
        tally.append((n, available, needed, absent))
    assert n == 22892
    table('cases.csv', HEADER, rows, write)
    table('tally.csv', 'row spell rescue absent', tally, write)
    print('Events with a new spell, crucial spell, previously absent crucial spell:',
          sum(bool(x) for _,x,y,z in tally), sum(bool(y) for _,x,y,z in tally),
          sum(bool(y&z) for _,x,y,z in tally))
    y = [r for r in rows if r[11] < 0]
    print(len(rows), 'spells', len(y), 'crucial', len({r[2] for r in y}), 'sources')
    print('Read', Counter(r[12]>0 for r in y), 'Results', Counter(r[-3] for r in y))
    for typ in ('saved','lost','longer','sooner'):
        z = [r for r in y if r[-3] == typ]
        for label in ['all','both live','mutual']:
            if label == 'both live':
                z = [r for r in z if r[14] == -1]
            if label == 'mutual':
                z = [r for r in z if r[-2:] == (1,1)]
            print(typ, label, len(z), len({r[2] for r in z}), z[:1])
    print('Censored',sum(-2 in r[14:] for r in y))


if __name__ == '__main__':
    replay('--write' in sys.argv)
