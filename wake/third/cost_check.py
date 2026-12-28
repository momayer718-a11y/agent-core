"""Independent check of integer costs for the four registered synthetic maps."""
from itertools import product


def evaluate():
    rows = []
    for seed, m, g in [(8301,20,3), (8302,18,5), (8303,20,4), (8304,20,6)]:
        counts = [0,0,0]
        for n in [3,6]:
            states = {}
            for path in product('TO',repeat=n):
                t,o,total = m+g,m,0
                for i,side in enumerate(path,1):
                    if side == 'T':
                        total += t
                        t = max(4,t-3)
                    else:
                        total += o
                        o = max(4,o-1)
                    if i == 3:
                        flipped = t < o
                        assert flipped == (4*path[:3].count('T') > g+3)
                k = path.count('T')
                baseline = m*n - n*(n-1)//2
                diff = total - baseline
                assert diff == k*(g+n+1-2*k)
                assert states.setdefault(k,(total,t,o)) == (total,t,o)
                if n == 6:
                    assert (diff < 0) == (g < 5 and k == 6)
                    if flipped:
                        counts[0 if diff < 0 else (1 if diff == 0 else 2)] += 1
            assert len(states) == n+1
        rows.append([seed,g,*counts])
    assert rows == [[8301,3,1,6,25],[8302,5,0,1,7],[8303,4,1,0,31],[8304,6,0,0,8]]
    return rows


def inspect_handoffs():
    """Group all first legs by public prices, then enumerate possible next legs."""
    layouts = [(8301,20,3), (8302,18,5), (8303,20,4), (8304,20,6)]
    paths = [''.join(p) for p in product('TO', repeat=3)]
    def cost(t, o, p):
        k = p.count('T')
        return sum(t-3*j for j in range(k)) + sum(o-j for j in range(len(p)-k))
    cases = []
    for seed, m, g in layouts:
        for k in range(4):
            t, o = m + g - 3*k, m - (3-k)
            prefix = [p for p in paths if p.count('T') == k]
            plans = {p: cost(t, o, p) for p in paths}
            best = sorted(p for p, c in plans.items() if c == min(plans.values()))
            cheap = [a for a, v in zip('TO', (t, o)) if v == min(t, o)]
            assert min(plans.values()) == min(plans['TTT'], plans['OOO'])
            assert plans['TTT'] - plans['OOO'] == 3 * (g+1-4*k)
            cases.append(dict(seed=seed, k=k, prices=[t, o], prefixes=prefix,
                              first_cost=cost(m+g, m, prefix[0]), cheap=cheap,
                              best=best, best_cost=min(plans.values()),
                              clash=not any(p[0] in cheap for p in best)))
    assert len({(r['seed'], *r['prices']) for r in cases}) == len(cases) == 16
    return cases


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    result = evaluate()
    print('seed gap cheaper tied dearer')
    for row in result:
        print(*row)
    print('total',*[sum(row[i] for row in result)for i in (2,3,4)])
    for row in inspect_handoffs():
        if row['clash']:
            print('opposite', row)
