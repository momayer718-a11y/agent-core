"""Exhaust the predeclared command space without making any visitor choices."""
import json
from itertools import product
from boards import SITES, ACTIONS, HERE, act, best, branch, require


def calibration():
    out = {}
    for s, (A, B, a, b, c, d, _) in SITES.items():
        require(A[a-1] == B[b-1] == A[c-1] and a != c and 1+d <= 3, 'initial or delay')
        limits = set()
        delta_pairs = 0
        maxA, source_opts = best(A, 'A')
        require(maxA == 2, 'A ceiling')
        for p, q, z in product(ACTIONS, repeat=3):
            on = branch(s, True, p, q, z)
            off = branch(s, False, p, q, z)
            sham = branch(s, True, p, q, z, True)
            neutral = branch(s, False, p, q, z, True)
            actual = act(A, p)
            require(on['ticks'][:2] == off['ticks'][:2], 'different forward channel')
            require(off['before'] == neutral['before'] == actual, 'off contamination')
            require(on['ticks'][1]['read'][b-1] == actual[a-1], 'wrong forward sample')
            require(on['before'][c-1] == on['sample'], 'wrong return value')
            require(all(on['before'][i] == actual[i] for i in range(4) if i != c-1), 'leak')
            changed = on['before'] != off['before']
            require(on['first'] == (1+d if changed else None), 'arrival time')
            require(off['first'] is None, 'cut returned a value')
            for t in (2, 3):
                require((on['ticks'][t]['edge'] is not None) == (t == 1+d), 'clock')
                if t < 1+d:
                    require(on['ticks'][t]['A'] == actual, 'premature change')
            require((sham['before'] != on['before']) ==
                    (actual[a-1] != A[a-1] and q[0] != str(b)), 'suppression')
            for arm in (on, off):
                require([r['site'] for r in arm['ticks'] if r['read'] is not None] ==
                        ['A', 'B', 'Z'], 'read budget')
                require(sum(t['action'] is not None for t in arm['ticks']) == 3, 'write budget')
            limits.add((best(on['ticks'][1]['read'], 'B')[0],
                        best(on['before'], 'Z')[0], best(off['before'], 'Z')[0]))
            delta_pairs += int(changed)
        require(0 < delta_pairs < 729 and all(i == j == 1 for _, i, j in limits), 'capacity')
        out[str(s)] = dict(paired_scripts=729, deliveries_with_change=delta_pairs,
                           ceilings_B_Zon_Zoff=[list(v) for v in sorted(limits)],
                           source_options=source_opts, arrival=1+d)
    return out


if __name__ == '__main__':
    result = calibration()
    print(result)
    with (HERE/'calibration.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
