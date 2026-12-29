"""Complete the censored timetable tests. Produce finite failure certificates."""
from functools import cache
from csv import DictReader
from itertools import combinations
from schedules import cohort, Search
from delay import ROOT, history, quote, step, updates, INF
from diamond import tsv

DIGITS = '0123456789ABC'


def label(h):
    return ''.join(DIGITS[j] for j in h)


def one_world(H, q, u, v, loop, five):
    """All reachable single states. None represents failure of the target."""
    plus, minus = updates(H, q)
    pending, graph = list(loop), {}
    for h in pending:
        if h in graph:
            continue
        bypass, cross, gap, _ = quote(h, u, v)
        choices = {}
        for price in ([0, gap] if 0 < gap < INF else [0]):
            nxt = step(h, cross if price < gap else bypass, plus, minus)
            if nxt[4] and (not five or all(nxt)):
                pending.append(nxt)
                choices[price] = nxt
            else:
                choices[price] = None
        graph[h] = choices
    # A deleted state must fail even with future prices tailored to that state.
    dead = {None: 0}
    while True:
        layer = {s: 1+max(dead[n] for n in arms.values())
                 for s, arms in graph.items() if s not in dead and
                 all(n in dead for n in arms.values())}
        if not layer:
            break
        dead.update(layer)
    return graph, dead


def solve(block, graph, dead):
    """Exact DFS on the remaining simultaneous starts. Prices are sixths."""
    order, path, rejected = {}, [], {}

    def search(group):
        if group in order:
            j = order[group]
            return ','.join(map(str, path[:j]))+'|'+','.join(map(str, path[j:]))
        if group in rejected:
            return None
        order[group] = len(path)
        keys = sorted({p for h in group for p in graph[h]})
        bound = 0
        for p in keys:
            after = set()
            for h in group:
                arms = graph[h]
                threshold = max(arms)
                after.add(arms[threshold] if p >= threshold else arms[0])
            doomed = [dead[z] for z in after if z in dead]
            if doomed:
                bound = max(bound, 1+min(doomed))
                continue
            y = tuple(sorted(after))
            path.append(p)
            found = search(y)
            if found is not None:
                return found
            path.pop()
            bound = max(bound, 1+rejected[y])
        rejected[group] = bound
        del order[group]
        return None

    answer = search(tuple(sorted(block)))
    return answer, rejected


def safe_prefix(H, q, u, v, loop, dead, rejected):
    # Match the upper bound for x with a finite price list protecting all five.
    full = Search(H, q, u, v, True)

    @cache
    def prefix(group, n):
        if not n:
            return ()
        if rejected.get(group, INF) <= n or any(dead.get(z, INF) <= n for z in group):
            return None
        for k, child in full.successors(group):
            rest = prefix(child, n-1)
            if rest is not None:
                return (k,)+rest
        return None

    root = tuple(sorted(loop))
    w = prefix(root, rejected[root]-1)
    assert w is not None
    return len(w), ','.join(map(str, w))


def tables():
    with (ROOT/'schedules.tsv').open() as f:
        old = {(int(r['case']), r['phases'], r['target']): r['feasible']
               for r in DictReader(f, delimiter='\t')}
    summary, solutions, certs, lower = [], [], [], []
    for case, H, q, u, v, initial in cohort():
        tr = history(H, q, u, v, initial)
        loop = tr[0][tr[3]:]
        weak, dead = one_world(H, q, u, v, loop, False)
        strong, dead5 = one_world(H, q, u, v, loop, True)
        solution, negatives = solve(loop, weak, dead)
        full, _ = solve(loop, strong, dead5)
        assert (solution is None) == (full is None)
        possible = 'no' if full is None else 'yes'
        if not full:
            lower.append((case, *safe_prefix(H, q, u, v, loop, dead, negatives)))
            for h, rank in sorted((z, k) for z, k in dead.items() if z):
                certs.append((case, 'one', rank, label(h)))
            for subset, rank in sorted(negatives.items()):
                certs.append((case, 'joint', rank, ','.join(map(label, subset))))
        initial = old[case, '*', 'x']
        assert initial == old[case, '*', 'five'] and initial in (possible, 'cut')
        summary.append((case, H, u, v, initial, possible, len(weak), len(dead)-1,
                        len(negatives) if not full else 0, full or '-'))
        if initial == 'cut':
            solutions.append((case, '*', possible, full or '-'))
            for a, b in combinations(range(len(loop)), 2):
                pair = f'{a},{b}'
                assert old[case, pair, 'five'] == old[case, pair, 'x'] == 'cut'
                answer, _ = solve([loop[a], loop[b]], strong, dead5)
                assert answer
                solutions.append((case, pair, 'yes', answer))
    assert len(solutions) == 3128
    return {'complete.tsv': tsv('case H u6 v6 prior final single doomed groups prices6', summary),
            'resolved.tsv': tsv('case phases both prices6', solutions),
            'prefixes.tsv': tsv('case safe prices6', lower),
            'exclusions.tsv': tsv('case type rank states', certs)}


if __name__ == '__main__':
    for name, body in tables().items():
        print(name, body.count('\n')-1)
