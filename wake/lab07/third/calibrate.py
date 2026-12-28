"""Exhaustive reachability and timing checks, prior to visits."""
import json
from field import MAPS, terrain, paths, scan, flip, pair, walk, require, earliest


def calibrate():
    out = []
    for seed, (d, body, _, _) in MAPS.items():
        base = terrain(seed, d)
        require(all(base[i] < base[i+1] for i in range(d)), 'ascent')
        require(all(base[i] > base[i+1] for i in range(d, 10)), 'descent')
        for n in (3, 10):
            for t in range(n+1):
                positions = {sum(p) for p in paths(t) if len(p) == t}
                require(positions == set(range(-t, t+1, 2)), 'reach')
        for o in paths(3):
            for p in paths(10):
                a = scan(base, o, p)
                require(a == scan(base, flip(o), flip(p)), 'mirror')
                require(len(a) == len(p)+1, 'cost')
        h = [body]*3
        def run(history):
            return walk(base, history, body, [1]*10, 'slope')
        k, b, m = run(h), run([]), run(flip(h))
        t, c = run(k[0]), run(b[0])
        kb, tc = pair(k, b), pair(t, c)
        for a in (kb, tc):
            require(a['signal'] is not None and a['signal'] < 10, 'no opportunity')
            require(a['kind'] == 'opposite' and a['both_continue'], 'timing')
        require(k[0] != b[0] and b == m, 'one-sided exposure')
        fixed = [body]*10
        require(scan(base, h, fixed) != scan(base, [], fixed), 'no signal')
        require(run(fixed) == run(list(fixed)), 'same rewrite')
        require(scan(base, [], k[0]) == scan(base, [], flip(k[0])), 'erase')
        out.append(dict(seed=seed, base=base, KB=kb, TC=tc,
                        earliest_TC=earliest(base, k[0], b[0]),
                        K=k, B=b, T=t, C=c, fixed_same_rewrite=True,
                        mirror_pairs=15*2047))
    return out


if __name__ == '__main__':
    print(json.dumps(calibrate(), ensure_ascii=False))
