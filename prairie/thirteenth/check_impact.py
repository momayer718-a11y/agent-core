"""Independent two-load calculation by linear superposition of single-load deficits."""
from itertools import combinations
from collections import Counter
from csv import reader
from pathlib import Path
import sys


def audit(folder):
    def get(file):
        return list(reader((folder / file).read_text().splitlines()))[1:]
    by = {}
    for row in get("layouts.csv"):
        mask, a, b, c, e = map(int, row[:5])
        by.setdefault(mask, {}).setdefault(a, []).append((b, c, e))
    # Deficit basis. U is the missing velocity and Y the missing displacement.
    Q = [2 * 6**t for t in range(129)]
    indices = range(6)
    pairings = list(combinations(indices, 2))
    names = ("neighbor", "other", "lost", "waiting")
    totals, events, order, extra, tab = (Counter() for _ in range(5))
    samples = {}
    for mask, roots in by.items():
        es = [p for i, p in enumerate(pairings) if mask & 1 << i]
        def far(b, c):
            return b != c and tuple(sorted((b, c))) not in es
        def basis(a):
            y = [[0]*6]
            u = [[int(i == a) for i in indices]]
            for s in range(128):
                U = u[-1]
                v = [6*w for w in U]
                for i, j in es:
                    v[i] -= U[i]-U[j]
                    v[j] += U[i]-U[j]
                u.append(v)
                y.append([6*(i+j) for i, j in zip(y[-1], U)])
            return y, u
        sources = [basis(a) for a in indices]
        for a, trays in roots.items():
            Y, U = sources[a]
            def trigger(triple, slack, stamp=0, target=None):
                b, c, e = triple
                if target is not None:
                    bonus = sources[target][0]
                    speed = Q[stamp]-U[stamp][target]
                for time in range(stamp+1, 129):
                    p = Y[time]
                    l, r = 2*(p[b]-p[c]), 2*(p[b]-p[e])
                    # Q[t] * Q[s] = 2 Q[t+s].
                    if target is not None:
                        h = bonus[time-stamp]
                        l += speed * (h[b]-h[c])
                        r += speed * (h[b]-h[e])
                    bound = slack * Q[time]
                    if abs(l)*8 > bound or abs(r)*8 > bound:
                        return time, (2 if min(abs(l), abs(r))*8 > bound else int(abs(l)>abs(r)))
                return 129, 3
            same = {r: all(y[r[1]] == y[r[2]] for y in Y) for r in trays}
            all_pairs = [(p, r) for p, r in combinations(trays, 2) if p[0] != r[0]]
            for j in range(1, 49):
                raw = {r:trigger(r, j) for r in trays}
                known = {}
                for p, r in all_pairs:
                    totals["total"] += 1
                    tab[mask, "total"] += 1
                    key = mask, a, p, r, j
                    if raw[p][0] > raw[r][0]:
                        p, r = r, p
                    t, k = raw[p]
                    s, l = raw[r]
                    if t == s:
                        totals["neither" if t == 129 else "simultaneous"] += 1
                        if k < 2 and l < 2 and p[k+1] == r[l+1]:
                            totals["shared_wheel"] += 1
                        order["neither" if t == 129 else "same", names[min(k,l)], names[max(k,l)]] += 1
                        continue
                    if k == 2:
                        totals["lost_first"] += 1
                        order["earlier", names[k], names[l]] += 1
                        continue
                    totals["controlled"] += 1
                    wheel = p[1+k]
                    if (t, wheel, r) not in known:
                        known[t, wheel, r] = trigger(r, j, t, wheel)
                    z, h = known[t, wheel, r]
                    order["earlier", names[k], names[h]] += 1
                    timing = ("still" if z == 129 else "opened") if s == 129 else (
                        "blocked" if z == 129 else "later" if z > s else "earlier" if z < s else "equal")
                    events[names[k], names[l], names[h], timing] += 1
                    remote = far(wheel, r[0])
                    silent = wheel not in r and same[r] and wheel != a
                    extra[str(int(remote)), str(int(silent)), names[k], names[l], names[h]] += 1
                    def record(label):
                        totals[label] += 1
                        tab[mask, label] += 1
                        if label not in samples or key < samples[label][0]:
                            samples[label] = key, [mask, a, *p, *r, j, k, t, l, s%129, h, z%129]
                    if (l, h) == (0, 1):
                        record("spoiled")
                    if (l, h) == (1, 0):
                        record("reversed")
                    if not (k or h):
                        record("both_right")
                    if l == 3 and h < 2:
                        record("revived")
                        if k == 0 and remote:
                            if h == 0:
                                record("far_chain")
                            if silent:
                                record("silent_error" if h else "silent_chain")
    for kind, computed in [("order", order), ("distance", extra), ("compare", events)]:
        assert dict(computed) == {tuple(r[:-1]):int(r[-1]) for r in get("pair_"+kind+".csv")}
    assert dict(totals) == {k:int(v) for k,v in get("pair_counts.csv")}
    assert {k:v[1] for k,v in samples.items()} == {k:list(map(int, z)) for k,*z in get("pair_cases.csv")}
    labels = (folder/"pair_graph.csv").read_text().splitlines()[0].split(",")[1:]
    for m,*vals in get("pair_graph.csv"):
        assert list(map(int,vals)) == [tab[int(m), k] for k in labels]
    print("Matched two-tray controls, distance strata, counts and examples:", totals["total"])


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
