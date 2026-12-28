"""Independent tabulation from the declared menus. No imports from the simulator."""
import csv
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Tank, Q/E, U/N, goals, cup trend, target, J/K and order
SPEC = {
    401: (13, (4,8), (1,3), (7,9), (5,6), 20, (5,9), 'JK'),
    402: (16, (11,5), (2,5), (13,10), (9,8), 26, (7,13), 'KJ'),
    403: (14, (3,8), (2,4), (10,7), (8,9), 26, (11,6), 'JK'),
    404: (15, (9,6), (1,2), (8,10), (7,6), 21, (9,6), 'KJ'),
}


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    with (ROOT/name).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def audit_space():
    sources, cases = read('first.csv'), read('possible.csv')
    seen = set()
    for r in sources:
        i = int(r['source'])-1
        s = 401 + i//2
        tank, mains, extra, goals, *_ = SPEC[s]
        x, y = r['path']
        a, b = mains['QE'.index(x)], extra['UN'.index(y)]
        goal = goals[i%2]
        nearest = min(abs(goal-a-t) for t in extra)
        err = abs(goal-a-b)
        ensure((s, goal, a+b, tank-a, 2+err, nearest, err-nearest) ==
               tuple(int(r[k]) for k in ('seed','goal','cup','q','cost','first_regret','second_regret')),
               'source arithmetic')
        seen.add((i,x,y))
    ensure(len(sources) == 32 and seen == set(product(range(8),'QE','UN')), 'source coverage')
    seen.clear()
    for r in cases:
        s, q, other, view = [int(r[k]) for k in ('seed','q','other','read')]
        arm, key = r['arm'], r['key']
        tank, mains, extra, goals, (old,p), t, doses, menu = SPEC[s]
        final = p + q + doses['JK'.index(key)]
        best = 'JK'[doses.index(t-p-q)]
        ensure(doses[0] != doses[1] and old != p, 'no decision contrast')
        after = str(other if arm == 'swap' else q)
        pre = '' if arm == 'late' else after
        ensure((pre, pre if view else '', after, best) ==
               tuple(r[k] for k in ('before','numeric','after','best')), 'readout')
        ensure((t,final,1+abs(t-final),abs(t-final)) ==
               tuple(int(r[k]) for k in ('goal','end','cost','regret')), 'delivery')
        seen.add((s,q,other,arm,view,key))
    expected = set()
    for s,(tank,mains,*_) in SPEC.items():
        qset = [tank-x for x in mains]
        expected.update(product([s],qset,qset,('early','late','swap'),range(2),'JK'))
    ensure(seen == expected and len(cases) == 192, 'successor coverage')
    return len(sources), len(cases)


if __name__ == '__main__':
    print('independent audit', audit_space())
