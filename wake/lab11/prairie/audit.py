"""Rebuild each transition using prefix counts and check all totals."""
import json
from pathlib import Path
import random
import sys

root = Path(__file__).parent


def score(x):
    pairs = [x[i:i+2] for i in range(len(x)-1)]
    plus = sum(p in ('01', '12', '20') for p in pairs)
    delta = plus - sum(p in ('10', '21', '02') for p in pairs)
    return int(delta >= 12) - int(delta <= -12)


def audit(name, seeds):
    rows = (root/(name+'.jsonl')).read_text().splitlines()
    expected = json.loads((root/(name+'.json')).read_text())
    assert len(rows) == len(seeds) and len(expected) == 6
    for s, line in zip(seeds, rows):
        r = json.loads(line)
        src = r['inputs']['direct']
        assert r['seed'] == s and len(src) == 24 and not r['inputs']['closed']
        assert sorted(src) == sorted(r['inputs']['shuffled'])
        assert all(a != b for a, b in zip(src, src[1:]))
        d = score(src)
        for mode in ('learn', 'fixed'):
            for arm in ('direct', 'shuffled', 'closed'):
                m, x = r['inputs'][arm], r[mode][arm]
                rng = random.Random(10*s+2)
                assert len(x) == 97 and x[0] == str(rng.randrange(3))
                edges = list(zip(m, m[1:]))
                for a, b in zip(x, x[1:]):
                    urn = '012'+''.join(j for i, j in edges if i == a)
                    assert sorted(urn)[int(rng.random()*len(urn))] == b
                    if mode == 'learn':
                        edges.append((a, b))
                w = tuple(score(x[t-24:t+1]) for t in (24, 48, 72, 96))
                end = w[3] if w[2] == w[3] else 0
                flags = [True, not d, end*d == 1, end*d == -1, bool(end),
                         w[0]*d == 1 and not w[3], not d and bool(end),
                         w == (0,)*4, x == x[0]*97]
                totals = expected[mode+'_'+arm]
                for key, flag in zip('n weak match reverse stable lost new quiet mono'.split(), flags):
                    totals[key] -= flag
                if arm == 'direct' and mode == 'learn' and (flags[5] or flags[6]):
                    print(s, d, w)
    assert all(not any(v.values()) for v in expected.values())
    print(name, 'OK', len(rows)*576)


audit('pilot', range(1, 65))
if len(sys.argv) == 1:
    audit('test', range(1001, 1257))
