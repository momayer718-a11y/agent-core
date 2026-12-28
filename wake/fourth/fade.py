"""逐步撤掉两款取用费。只读开场，按可行末态枚举，再用单款界独立核价。"""
from collections import Counter
from fractions import Fraction as F
from itertools import product, combinations
from random import Random
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
START = HERE.parent / "lab10" / "fourth" / "free" / "openings.jsonl"
RING = "abcdefghijklmnop"
K, D = "ABCD", "KTHN"
TOOLS = K + D
LEN = dict(zip(D, (2, 4, 7, 11)))
ORDERS = {2: ((11, 5), (13, 4)), 3: ((15, 5), (9, 4))}


def check(x, why):
    if not x:
        raise ValueError(why)


def dist(a, b):
    if "x" in (a, b):
        return 3
    if a == b:
        return 0
    return 1 if abs(ord(a) - ord(b)) in (1, 15) else 3


def relation(p, t, mixed):
    hits, direct, visible = [], [], []
    for k in K:
        ranking = sorted((dist(p[k], p[d]), d) for d in D)
        v, d = ranking[0]
        if v >= ranking[1][0] or v == 3:
            continue
        if t[k] == LEN[d] and v == 0:
            direct.append(k+d)
        if t[k] + LEN[d] in mixed:
            visible.append(k+d)
            if v == 0:
                hits.append(k+d)
    return len(hits), len(direct), len(visible)


def enumerate_ends(data, truth, places):
    start = data["world"]["pos"]
    # 任一混合产品只有两种正确选向。两款用到的长度集合互斥。
    jobs = ORDERS[data["g"]]
    pairs = [[k+d for k in K for d in D if truth[k] + LEN[d] == goal]
             for goal, quantity in jobs]
    check(list(map(len, pairs)) == [2, 2], "orders")
    adj = {(u, v):dist(u, v) for u in places for v in places}
    best, keep = {}, {}
    for first, second in product(*pairs):
        used = first + second
        check(len(set(used)) == 4, "disjoint")
        leftover = [k for k in TOOLS if k not in used and start[k] != "x"]
        check(len(leftover) <= 1, "one possible obstruction")
        for coords in product(places, repeat=4):
            load = Counter(z for z in coords if z != "x")
            if any(n > 2 for n in load.values()):
                continue
            extras = [k for k in leftover if load[start[k]] == 2]
            m = sum(start[u] != z for u, z in zip(used, coords)) + len(extras)
            if m > 4:
                continue
            i, j, k, l = coords
            d1, d2 = adj[i, j], adj[k, l]
            rate = jobs[0][1]*d1 + jobs[1][1]*d2
            if m not in best or rate < best[m]:
                best[m], keep[m] = rate, set()
            if rate != best[m]:
                continue
            # 不必移动的无关物品保持原位。唯一被挤走的物品可去任何合法位置。
            for spot in places if extras else ["x"]:
                if spot != "x" and load[spot] >= 2:
                    continue
                final = start | dict(zip(used, coords))
                if extras:
                    final[extras[0]] = spot
                key = "".join(final[t] for t in TOOLS)
                keep[m].add((key, first, second, d1, d2))
    check(best[4] == 0 and best[0] == 27, "endpoint")
    return best, keep


def compact(values):
    return sorted(set(values))


def envelope(tariffs):
    # 同搬动数下只有取用费最低者可能在 q>0 取到最优。q=0 唯一最省末态为原地。
    xs = {F(0), F(1)}
    for (a, b), (c, d) in combinations(tariffs.items(), 2):
        if b != d:
            x = F(c-a, b-d)
            if 0 < x < 1:
                xs.add(x)
    def winners(q):
        score = {m: m + q*rate for m, rate in tariffs.items()}
        return sorted(m for m in score if score[m] == min(score.values()))
    points = sorted(x for x in xs if x in (0, 1) or len(winners(x)) > 1)
    rows = []
    for i, x in enumerate(points):
        rows.append((str(x), x, winners(x)))
        if i+1 < len(points):
            y = points[i+1]
            rows.append((f"({x},{y})", (x+y)/2, winners((x+y)/2)))
    return rows


def case(row):
    g = row["g"]
    p = row["world"]["pos"]
    places = [z for z in RING if z not in row["world"]["closed"]] + ["x"]
    check(len(places)-1 in (7, 10), "capacity")
    t = dict(zip(K, Random(row["seed"]).sample((2, 4, 7, 11), 4)))
    goals = dict(ORDERS[g])
    old = [u for u in K if p[u] != "x"]
    check(len(old) == (row["arm"] == "L"), "opening")
    for u in old:
        check(all(t[u] == LEN[d] for d in D if p[u] == p[d]), "original pair")
        check(sum(p[u] == p[d] for d in D) == 1, "unique")
    check(sum(v != "x" for v in p.values()) == 2*len(old), "loose")
    near = bool(old and any(dist(p[old[0]], z) == 1 for z in places))
    charged = next((n for goal, n in goals.items() if any(
        goal - t[u] in LEN.values() for u in old)), None)
    lines, endings = enumerate_ends(row, t, places)
    table = []
    examples = {}
    for label, q, mm in envelope(lines):
        # 每款不搬须付 3nq。无现成可用单件则搬一次仍要付 3nq。
        # 可借旧物时搬一次至邻台只付 1+nq。两件同台总能以两次搬动达成。
        formula = sum(min(F(2), 3*n*q, 1+n*q if n == charged and near else F(2))
                      for n in goals.values())
        check(formula == min(k + q*v for k, v in lines.items()), "independent price")
        opts = set().union(*(endings[m] for m in mm))
        worlds = {v[0] for v in opts}
        decoded = {}
        for pos, pair1, pair2, d1, d2 in opts:
            z = dict(zip(TOOLS, pos))
            check(all(c <= 2 for c in Counter(a for a in pos if a != "x").values()), "capacity")
            cost = sum(p[a] != z[a] for a in TOOLS)
            check(cost in mm and cost <= 12 and not set(pos) & set(row["world"]["closed"]), "move")
            for (goal, amount), pair, distance in zip(goals.items(), (pair1, pair2), (d1, d2)):
                k, d = pair
                check(t[k] + LEN[d] == goal and dist(z[k], z[d]) == distance, "product")
                cost += q*amount*distance
            check(cost == formula, "witness")
            decoded[pos] = relation(z, t, goals)
        key = ",".join(map(str, mm))
        examples[key] = min(opts)
        table.append(dict(q=label, moves=mm, distinct=len(worlds),
                          together=compact(v[0] for v in decoded.values()),
                          identical=compact(v[1] for v in decoded.values()),
                          visible=compact(v[2] for v in decoded.values()),
                          beside=compact(int(a==1)+int(b==1) for _,_,_,a,b in opts)))
    return dict(slot=row["slot"], seed=row["seed"], stage=g, arm=row["arm"], near=near,
                quantity_displaced=charged, rates={str(k):lines[k] for k in sorted(lines)},
                prices=table, witnesses=examples)

def measure():
    raw = START.read_bytes()
    inputs = [json.loads(line) for line in raw.splitlines()]
    check(len(inputs) == 48 and [r["slot"] for r in inputs] == list(range(1, 49)), "slots")
    records = [case(r) for r in inputs if r["arm"] in ("L", "B")]
    check(len(records) == 16 and len({(r["arm"],r["seed"],r["stage"]) for r in records}) == 16, "sample")
    endpoints = sum(r["prices"][-1]["distinct"] for r in records)
    tests = dict(
        clear=all([v["q"] for v in r["prices"]] ==
                  ["0", "(0,2/15)", "2/15", "(2/15,1/6)", "1/6", "(1/6,1)", "1"]
                  and [v["together"] for v in r["prices"]] == [[0],[0],[0,1],[1],[1,2],[2],[2]]
                  for r in records if r["arm"] == "B"),
        neighbor=any(v["q"].startswith("(") and 0 not in v["beside"]
                     for r in records if r["arm"] == "L" for v in r["prices"]),
        zero=all(r["prices"][0]["moves"] == [0] and r["prices"][0]["distinct"] == 1
                 and r["prices"][0]["together"] == [0]
                 and r["prices"][0]["identical"] == [int(r["arm"] == "L")] for r in records))
    return dict(openings_sha256=sha256(raw).hexdigest(), n=len(records),
                layouts_at_one=endpoints, tests=tests, cases=records)


if __name__ == "__main__":
    result = measure()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        check(len(sys.argv) == 1, "usage: fade.py [--emit]")
        saved = json.loads((HERE / "fade.json").read_text())
        check(json.dumps(saved, sort_keys=True) == json.dumps(result, sort_keys=True), "changed")
        print("Verified", result["tests"], result["layouts_at_one"])
