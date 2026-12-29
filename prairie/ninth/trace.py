"""Unroll the two marks selected by the precommitted rule, with one-pulse twins."""
from world import advance, hit, read, table
from fresh import circles, break_once, prior_fault

HEADER = ('life ring seed target phase age edge case t scan cell facing '
          'q0 q1 q2 q3 q4 q5 aligned flipped to direction laid target_after')


def selected():
    order = ('life', 'seed', 'target', 'heavy', 'light', 'phase', 'age')
    return sorted(({k: int(v) for k, v in r.items() if k != 'result'}
                   for r in read('marks.csv') if r['dormant'] == '1'),
                  key=lambda r: tuple(r[k] for k in order))


def rows():
    choices = selected()
    needed = {(r['life'], r['ring']) for r in choices}
    worlds = {key[:2]: (key, b, old) for key, b, old, _, _ in circles() if key[:2] in needed}
    for m in choices:
        key, b, old = worlds[m['life'], m['ring']]
        life, _, _, target = key
        i, age, edge = m['phase'], m['age'], m['edge']
        for name in ('normal', 'fault', 'less', 'both', 'gate'):
            s = old[(i-age)%len(old)]
            gate = name == 'gate'
            for t in range(-age, 85):
                skip = -1
                if t == -age and name in ('less', 'both'):
                    skip = edge
                if t == 0 and name in ('fault', 'both', 'gate'):
                    skip = target
                allow = t <= 0 or not gate or hit(old[(i+t)%len(old)])
                ns, deposit, turn = advance(b, life, s, allow, skip)
                if t > 0 and deposit == target:
                    gate = False
                x, z, q = s
                yield (*key, i, age, edge, name, t, x, z//4, z%4, *q, int(z//4 == (x+3)%6),
                       int(turn), ns[1]//4, ns[1]%4, deposit, ns[2][target])
                s = ns


if __name__ == '__main__':
    table('trace.csv', HEADER, rows())
