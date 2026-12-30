"""Independent replay from cumulative flows and explicit alternatives for the gap."""

from collections import Counter, defaultdict
from itertools import combinations
import json

from audit_graph import ACTIONS, LAYOUTS, ROOT, by_layout, line, require, rows, run, stock


def words(width):
    return ["".join(str((i >> (2*j)) % 4) for j in range(width-1, -1, -1))
            for i in range(4**width)]


def cumulative(tape):
    a, d = [0], [0]
    for symbol in tape:
        a.append(a[-1] + (symbol in "23"))
        d.append(d[-1] + (symbol in "13"))
    return a, d


def audit_fit(c, table, rule, grid, hist):
    tapes, ports = [], {"in": [], "out": []}
    options = {u: Counter() for u in ACTIONS}
    for w in words(4):
        script = w * 8
        ys = run(table, 0, script)[1]
        tapes.append(ys)
        a, d = cumulative(ys)
        for t, (u, p) in enumerate(zip(map(int, script), map(int, ys), strict=True)):
            options[u][p] += 1
            for bit, name in ((1, "out"), (2, "in")):
                if bit & u:
                    ports[name].append((a, d, t, bool(p & bit)))
    require(len(grid) == 50 and len(hist) == 4)
    for u in ACTIONS:
        count = [options[u][v] for v in ACTIONS]
        require(count == [int(hist[u]["n"+str(v)]) for v in ACTIONS])
        require(int(rule["majority"][u]) == count.index(max(count)))
        require(rule["common"][u] == (str(count.index(max(count))) if count.count(0) == 3 else "?"))
    found = {"in": [], "out": []}
    for r in grid:
        name, p, q = r["port"], int(r["a"]), int(r["d"])
        sign = 1 if name == "in" else -1
        active = ports[name]
        values = [(sign*(a[max(0,t-p)]-d[max(0,t-q)]), y) for a, d, t, y in active]
        yes = [v for v, flag in values if flag]
        no = [v for v, flag in values if not flag]
        lo, hi = max(yes), min(no)
        require((len(yes), len(no), lo, hi, int(lo < hi)) ==
                tuple(int(r[k]) for k in ("yes", "no", "max_yes", "min_no", "feasible")))
        if lo < hi:
            found[name].append([p, q, lo, hi])
    require(found["in"] == rule["in"] and found["out"] == rule["out"])
    # Specialize only after verifying the actual surviving threshold families.
    require(not found["out"] or found["out"] == [[3, 0, -1, 0]])
    if found["in"]:
        n = sum(map(int, c))
        require(found["in"] == [[0, 3, n-1, n]])
    if min(c) >= "2":
        require(found["in"] and found["out"])
    return tuple(tapes)


def forecast(rule, u, incoming, outgoing):
    # incoming and outgoing here are the two boundary features, with sign restored.
    if (u & 1 and not rule["out"]) or (u & 2 and not rule["in"]):
        return "?"
    receive = bool(u & 2) and incoming < rule["in"][0][-1]
    deliver = bool(u & 1) and outgoing > 0
    return str(2 * receive + deliver)


def consensus(options):
    return next(iter(options)) if len(options) == 1 else "?"


def evaluate(c, rule, table, cases, scripts):
    logs = []
    results = {(r["mode"], int(r["tick"])): [0]*7 for r in cases}
    require(len(results) == 100)
    for w in scripts:
        requests = list(map(int, (w * 5)[:21]))
        states, ys = [0], []
        for u in requests:
            y, x = table[states[-1]][u]
            states.append(x)
            ys.append(y)
        tape = "".join(map(str, ys))
        logs.append(tape)
        a, d = cumulative(tape)
        lost = ys[10]
        alternatives = [(z, stock(z) == stock(states[11])) for _, z in table[states[10]]]
        for t in range(11, 21):
            u, y = requests[t], ys[t]
            fi = a[t] - d[t-3]
            fo = a[t-3] - d[t]
            clean = forecast(rule, u, fi, fo)
            rev = forecast(rule, u, a[t]-d[t]+d[3], a[t]-a[3]-d[t])
            # Replace one contribution to each cumulative sum, without reusing the reader.
            gap, net = set(), set()
            past = t >= 14
            for possible in ACTIONS:
                da = (possible >> 1) - (lost >> 1)
                dd = (possible & 1) - (lost & 1)
                p = forecast(rule, u, fi + da - past * dd, fo + past * da - dd)
                gap.add(p)
                if da == dd:
                    net.add(p)
            blind_model, net_model = set(), set()
            following = []
            for z, eligible in alternatives:
                p, new = table[z][u]
                blind_model.add(str(p))
                if eligible:
                    net_model.add(str(p))
                if p == y:
                    following.append((new, eligible))
            alternatives = following
            require(any(eligible for _, eligible in alternatives))
            current = "?" if u else "0"
            answers = (("common", current), ("stock", current), ("majority", rule["majority"][u]),
                       ("clean", clean), ("net", consensus(net)), ("gap", consensus(gap)),
                       ("reverse", rev), ("model", str(y)), ("model_net", consensus(net_model)),
                       ("model_gap", consensus(blind_model)))
            for mode, symbol in answers:
                cell = results[mode, t+1]
                outcome = 2 if symbol == "?" else int(symbol != str(y))
                cell[outcome] += 1
                if u:
                    cell[outcome+3] += 1
                if mode in ("gap", "net", "reverse"):
                    cell[6] += symbol != clean
    fields = ("correct", "wrong", "unanswered", "active_correct", "active_wrong", "active_unanswered",
              "unlike_clean")
    for row in cases:
        key = row["mode"], int(row["tick"])
        require(results[key] == [int(row[k] or "0") for k in fields], c, key, results[key])
    return logs


def arbitrary(c, table, rule, r):
    # Quotient by the two recent bit queues. Tail zeros have no effect on the counts.
    seen = {(0, 0, 0)}
    layer = set(seen)
    bad_depth = None
    length, counts = 0, [0,0,0]
    while layer:
        dest = set()
        for x, incoming, outgoing in layer:
            qty = stock(x)
            for u, (y, z) in enumerate(table[x]):
                p = forecast(rule, u, qty + outgoing.bit_count(), qty - incoming.bit_count())
                status = 2 if p == "?" else int(p != str(y))
                counts[status] += 1
                if status == 1 and bad_depth is None:
                    bad_depth = length
                dest.add((z, (2*incoming + (y >> 1)) & 7, (2*outgoing + (y & 1)) & 7))
        layer = dest - seen
        seen.update(layer)
        length += 1
    if min(c) >= "2":
        require(counts[1:] == [0, 0])
    require((bad_depth is None) == (int(r["wrong"]) == 0))
    if bad_depth is not None:
        require(bad_depth == len(r["prefix"]))
        x, log = run(table, 0, r["prefix"])
        u = int(r["query"])
        a, d = cumulative(log)
        require(log == r["replies"] and str(table[x][u][0]) == r["truth"])
        require(forecast(rule, u, a[-1]-d[-4], a[-4]-d[-1]) == r["prediction"] != r["truth"])
    # Recount the finer quotient from all length-four suffixes plus shorter runs from empty.
    suffix = {(x, "") for x in table}
    early = {(0, "")}
    for step in range(4):
        ext = {(z, s+str(p)) for x, s in suffix for p, z in table[x]}
        if step < 3:
            early.update((z, s+str(p)) for x, s in list(early) if len(s) == step for p, z in table[x])
        suffix = ext
    nodes = early | suffix
    require(len(nodes) == int(r["nodes"]))
    scores = [0, 0, 0]
    for x, s in nodes:
        inc = sum(j in "23" for j in s[-3:])
        out = sum(j in "13" for j in s[-3:])
        for u, (y, _) in enumerate(table[x]):
            p = forecast(rule, u, stock(x) + out, stock(x) - inc)
            scores[2 if p == "?" else int(p != str(y))] += 1
    require(scores == [int(r[key]) for key in ("correct", "wrong", "unanswered")])


def partitions(tables, pairs):
    # Refine one disjoint union, so initial states may be equivalent across layouts.
    equiv = {(c, x): 0 for c, table in tables.items() for x in table}
    depth = {}
    i = 0
    while True:
        i += 1
        groups, new = {}, {}
        for c, x in equiv:
            signature = tuple((p, equiv[c, z]) for p, z in tables[c][x])
            new[c, x] = groups.setdefault(signature, len(groups))
        for a, b in pairs:
            if new[a, 0] != new[b, 0]:
                depth.setdefault((a, b), i)
        if new == equiv:
            return depth
        equiv = new


def audit():
    frozen = json.loads((ROOT / "frozen.json").read_text(encoding="utf-8"))
    grid, hist, groups = defaultdict(list), defaultdict(list), defaultdict(list)
    for name, target in (("training", grid), ("histograms", hist)):
        for r in rows(name):
            target[r["train"]].append(r)
    scores, full = by_layout("scores"), by_layout("global")
    scripts = [w for w in words(5) if w != w[0]*5]
    tables, logs = {}, {}
    for i, row in enumerate(rows("cohorts")):
        c, key = row["layout"], row["train"]
        require(c == LAYOUTS[i] and row["deploy"] == "H%02d" % ((47*i+19)%81))
        table = tables[c] = line(c)[0]
        rule = frozen[key]
        tapes = audit_fit(c, table, rule, grid[key], hist[key])
        groups[tapes].append(c)
        require(groups[tapes][0] == row["first_identical_tapes"])
        logs[c] = evaluate(c, rule, table, scores[c], scripts)
        arbitrary(c, table, rule, full[c][0])
    pairs = {v for group in groups.values() for v in combinations(group, 2)}
    require(len(pairs) == 80 and len(groups) == 38)
    depth = partitions(tables, pairs)
    require(len(depth) == 13)
    for r in rows("pairs"):
        a, b, test = r["left"], r["right"], r["shortest_test"]
        require((a, b) in pairs and logs[a] == logs[b])
        require(int(r["same_all_future"]) == int((a, b) not in depth))
        if test:
            require(len(test) == depth[a, b])
            x = run(tables[a], 0, test)[1]
            y = run(tables[b], 0, test)[1]
            require(x == r["out_left"] and y == r["out_right"] and x != y)
    print("Independent flow check: 4050 training fits, 8262000 scored trials, arbitrary prefixes, 80 pairs")


if __name__ == "__main__":
    audit()
