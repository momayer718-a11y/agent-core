"""Put an identical tray at every vertex. No list of ports selected by ground truth."""
from collections import Counter
from itertools import combinations, permutations
from wheels import advance, at_rest, distance, edges, graph, graphs, publish, sys, contact
from impact import series, launch


def automorphisms(g):
    n = len(g)
    for p in permutations(range(n)):
        if any(len(g[i]) != len(g[p[i]]) for i in range(n)):
            continue
        if all(p[j] in g[p[i]] for i in range(n) for j in g[i] if i < j):
            yield p


def tied(n, states):
    return [(u, v) for u, v in edges(n)
            if all(z[1][u] == z[1][v] for z in states[:n])]


def ambiguous(g, twins):
    ans = []
    for b, nb in enumerate(g):
        options = []
        for u, v in twins:
            if b in (u, v) or (u in nb) == (v in nb):
                continue
            options.append((u, v) if u in nb else (v, u))
        ans.append(sorted(options))
    return ans


def passive(when, n, j, stop=128):
    ans = []
    for b in range(n):
        a = sorted((when[b, i][j-1] or stop+1, i) for i in range(n) if b != i)
        first, last = a[-2][0], a[-1][0]
        if first > stop:
            ans.append((-1, 0))
        else:
            ans.append((a[-1][1] if last > first else -2, first))
    return ans


def stage(g, root, j, watch=(), end=128, coupled=True, trace=False):
    """No motion test gates a new job. 'watch' is used only for logs."""
    n = len(g)
    active = [[q for q in range(n) if q != b] for b in range(n)]
    answer = [(-1, 0)] * n
    state = at_rest(n, (root,))
    split = {}
    history = []
    for t in range(1, end+1):
        x, v, q = state = advance(g, *state)
        for p in watch:
            if p not in split and x[p[0]] != x[p[1]]:
                split[p] = t
        receiving = []
        for b, possible in enumerate(active):
            if not possible:
                continue
            next_set = [i for i in possible if 16*abs(x[b]-x[i]) <= j*q]
            if len(next_set) == 1:
                receiving.extend(next_set)
                answer[b] = (next_set[0], t)
                active[b] = []
            elif next_set:
                active[b] = next_set
            else:
                answer[b] = (-2, t)
                active[b] = []
        if trace:
            history.append((t, x, v, q, tuple(receiving), tuple(map(tuple, active))))
        if receiving and coupled:
            state = launch(state, receiving)
    return answer, split, history


def kind(nb, u):
    if u < 0:
        return "wait" if u == -1 else "lost"
    return "neighbor" if u in nb else "other"


def describe(ans):
    return "".join(str(x) if x>=0 else ("?" if x == -1 else "x") for x,t in ans)


def run():
    n = 6
    hist, contrast, flags, guard = (Counter() for _ in range(4))
    samples = {}
    runs = [["mask", "root", "j", "external", "loaded", "external_times", "loaded_times"]]
    for mask in graphs():
        g = graph(n, mask)
        permutations_ok = list(automorphisms(g))
        for a in range(n):
            d = distance(g, a)
            twins = tied(n, series(g, a, n))
            protected = {p for p in twins if any(f[a] == a and f[p[0]] == p[1]
                                                  for f in permutations_ok)}
            guard["roots"] += 1
            guard["equal"] += len(twins)
            guard["exchangeable"] += len(protected)
            ambiguous_here = ambiguous(g, twins)
            cut = contact(g, a)
            for j in range(1, 49):
                before = passive(cut, n, j)
                after, split, history = stage(g, a, j, twins, trace=True)
                assert not (set(split) & protected)
                # Record which arms were present just before the first possible split.
                def times(z):
                    return " ".join(str(t) for _,t in z)
                runs.append([mask,a,j,describe(before),describe(after),times(before),times(after)])
                for b in range(n):
                    groups = ["all"] + (["remote"] if d[b] >= 2 else [])
                    nbs = g[b]
                    prev, final = before[b][0], after[b][0]
                    for l in groups:
                        for mode, u in (("external", prev), ("loaded", final)):
                            hist[l, mode, kind(nbs,u)] += 1
                            if u >= 0:
                                hist[l, mode, "numerator"] += len(nbs)
                        contrast[l, kind(nbs,prev), kind(nbs,final)] += 1
                    seen = set()
                    for c,e in ambiguous_here[b]:
                        t = split.get(tuple(sorted((c,e))))
                        decision = {"ambiguous"}
                        if not t:
                            decision.add("tied")
                        else:
                            decision.add("split")
                            live = t == 1 or all(k in history[t-2][-1][b] for k in (c,e))
                            if live:
                                decision.add("live")
                            else:
                                decision.add("retired")
                            if final in (c,e):
                                decision.add("usable" if final == c else "mistake")
                                assert live
                        for flag in decision:
                            seen.add(flag)
                            key = mask,a,j,b,c,e
                            if flag not in samples or key < samples[flag][0]:
                                samples[flag] = key, [*key, t or 0, *after[b]]
                    for l in groups:
                        for flag in seen:
                            flags[l, flag] += 1
    columns = ["neighbor","other","lost","wait","numerator"]
    bits = ["ambiguous","tied","split","live","retired","usable","mistake"]
    return {
        "fan_runs.csv": runs,
        "fan_modes.csv": [["scope","mode",*columns],
                          *[[l,m,*(hist[l,m,c] for c in columns)]
                            for l in ("all","remote") for m in ("external","loaded")]],
        "fan_contrast.csv": [["scope","external","loaded","number"],
                             *[[*k,v] for k,v in sorted(contrast.items())]],
        "fan_twins.csv": [["scope",*bits],
                          *[[l,*(flags[l,c] for c in bits)] for l in ("all","remote")]],
        "fan_symmetry.csv": [["measure","number"],*sorted(guard.items())],
        "fan_cases.csv": [["event","mask","root","j","hub","neighbor","other","split","dest","tick"],
                          *[[k,*v[1]] for k,v in sorted(samples.items())]]
    }


if __name__ == "__main__":
    publish(run(),sys.argv[1])
