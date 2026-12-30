"""Independent checker. Packed occupancies and reverse graph searches."""

from collections import Counter, defaultdict, deque
import csv
from itertools import combinations, product
from pathlib import Path

import residue

ROOT = Path(__file__).resolve().parent
ACTIONS = range(4)
LAYOUTS = tuple("".join(p) for p in product("123", repeat=4))


def require(condition, *details):
    if not condition:
        raise ArithmeticError(details or "verification mismatch")


def rows(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def by_layout(name):
    groups = defaultdict(list)
    for r in rows(name):
        groups[r["layout"]].append(r)
    return groups


def load(n):
    return "".join(str((n >> i) % 4) for i in (6, 4, 2, 0))


def stock(n):
    return sum(map(int, load(n)))


def line(layout):
    a, b, c, d = map(int, layout)
    out = {}
    queue = [0]
    paths = {0: ""}
    for n in queue:
        i, j, k, m = n >> 6, (n >> 4) & 3, (n >> 2) & 3, n & 3
        # Moving one object one slot lowers the base-four encoding by 48, 12 or 3.
        z = n - 48 * (i > 0 and j < b) - 12 * (j > 0 and k < c) - 3 * (k > 0 and m < d)
        enable = 2 * (i < a) + (m > 0)
        out[n] = []
        for u in ACTIONS:
            y = enable & u
            dest = z + (0, -1, 64, 63)[y]
            out[n].append((y, dest))
            if dest not in paths:
                queue.append(dest)
                paths[dest] = paths[n] + str(u)
    return out, paths


def pair(x, z):
    return (x, z) if x < z else (z, x)


def product_graph(table):
    # Start at pairs distinguished immediately and traverse predecessors.
    reverse = defaultdict(set)
    edges, depth = {}, {}
    for a, b in combinations(sorted(table), 2):
        v = a, b
        edges[v] = set()
        for (p, x), (q, z) in zip(table[a], table[b], strict=True):
            if p != q:
                depth[v] = 1
            elif x != z:
                w = pair(x, z)
                edges[v].add(w)
                reverse[w].add(v)
    queue = deque(depth)
    while queue:
        w = queue.popleft()
        for v in reverse[w]:
            if v not in depth:
                depth[v] = depth[w] + 1
                queue.append(v)
    representatives = {x: min(z for z in table if pair(x, z) not in depth) for x in table}
    return {v: edges[v].intersection(depth) for v in depth}, depth, representatives


def peel(graph):
    preds = defaultdict(set)
    left = {}
    for i, children in graph.items():
        left[i] = len(children)
        for child in children:
            preds[child].add(i)
    value = dict.fromkeys(graph, -1)
    queue = deque(i for i in graph if not left[i])
    while queue:
        child = queue.popleft()
        value[child] = 1 + max((value[i] for i in graph[child]), default=0)
        for i in preds[child]:
            left[i] -= 1
            if not left[i]:
                queue.append(i)
    return value


def run(table, x, path):
    log = ""
    for u in path.strip("-"):
        y, x = table[x][int(u)]
        log += str(y)
    return x, log


def inspect_trace(r, table, rank, depth):
    h = int(r["before"], 4)
    a = table[h][int(r["input"])][1]
    b = table[h][int(r["alternative"])][1]
    if r.get("mode") == "net" or "period" in r:
        require(stock(a) == stock(b))
    if "mode" in r:
        require(run(table, 0, r["start_path"])[0] == h)
        require((load(a), load(b)) == (r["a"], r["b"]))
        require(rank[pair(a, b)] == int(r["bound"]))
    for t, u in enumerate(r["approach"].strip("-") + r["loop"].strip("-"), 1):
        if t == len(r["approach"].strip("-")) + 1:
            require((load(a), load(b)) == (r["at_a"], r["at_b"]))
        y, a = table[a][int(u)]
        z, b = table[b][int(u)]
        require(y == z and pair(a, b) in depth)
        if "period" in r and (t - int(r["first"])) % int(r["period"]) == 0:
            require(same_read(a, b, r["mask"]))
    require((load(a), load(b)) == (r["at_a"], r["at_b"]))
    if "period" in r:
        require(len(r["loop"]) % int(r["period"]) == 0 and r["loop"] != "-")
    elif r["type"] == "finite":
        require(int(r["bound"]) == len(r["approach"].strip("-")) + 1 and r["loop"] == "-")
    else:
        require(r["loop"] != "-")
    require(len(r["test"]) == depth[pair(a, b)])
    for x, field in ((a, "out_a"), (b, "out_b")):
        require(run(table, x, r["test"])[1] == r[field])
    require(r["out_a"] != r["out_b"])


def same_read(x, z, mask):
    return sum(int(a) - int(b) for a, b, m in zip(load(x), load(z), mask) if m == "1") % 2 == 0


def evidence(table, paths, files, label, graph, depth, classes):
    rank = peel(graph)
    for name in ("witnesses", "alias"):
        for r in files[name][label]:
            inspect_trace(r, table, rank, depth)
    for r in files["reachable"][label]:
        x = int(r["load"], 4)
        require((paths[x] or "-") == r["prefix"] and load(classes[x]) == r["future"])
        require(table[x] == [(int(r[f"out{u}"]), int(r[f"to{u}"], 4)) for u in ACTIONS])
    require(len(table) == len(files["reachable"][label]))
    roots, groups = {}, {}
    raw = {x: {z for y, z in actions} for x, actions in table.items()}
    conditioned = {(x, stock(z)-stock(x)): {w for w in raw[x] if stock(w) == stock(z)}
                   for x in table for z in raw[x]}
    for r in files["events"][label]:
        x, u = int(r["before"], 4), int(r["input"])
        y, z = table[x][u]
        delta = stock(z) - stock(x)
        require((y, z, delta) == (int(r["reply"]), int(r["actual"], 4), int(r["change"])))
        for mode, opts in (("blind_", raw[x]), ("net_", conditioned[x, delta])):
            waits = {rank.get(pair(z, w), 0) for w in opts}
            bound = -1 if -1 in waits else max(waits)
            answers = ""
            for q in ACTIONS:
                permitted = {table[w][q][0] for w in opts}
                answers += str(min(permitted)) if len(permitted) == 1 else "?"
            info = (len(opts), len({classes[w] for w in opts}), bound, answers)
            require(info == tuple(int(r[mode+k]) for k in ("loads", "futures", "bound"))
                    + (r[mode+"answers"],), label, r)
        groups[x, delta] = info
        if bound:
            require(len(opts) == 2)
            roots[x, u] = tuple(sorted(opts))
    # In a second request family expose only net change, keeping the same state edges.
    # The unknown action can then be matched to an observed delta by residue.predict.
    model = {}
    for x, row in table.items():
        model[load(x)] = {}
        for u, (y, w) in enumerate(row):
            model[load(x)]["R"+str(u)] = [str(y), load(w)]
            model[load(x)]["D"+str(u)] = ["D"+str(stock(w)-stock(x)), load(w)]
    require(len(files["net_groups"][label]) == len(groups))
    for r in files["net_groups"][label]:
        x, delta = int(r["before"], 4), int(r["change"])
        opts = conditioned[x, delta]
        require(set(map(load, opts)) == set(r["options"].split()))
        require(groups[x, delta] == (int(r["loads"]), int(r["futures"]), int(r["bound"]), r["answers"]))
        q = (x + delta) % 4
        got = residue.predict(model, [load(x)], [[None, "D"+str(delta)]], "R"+str(q))
        require(got == {"states": sorted(map(load, opts)),
                        "outputs": sorted({str(table[w][q][0]) for w in opts})})
    return roots


def sensor_check(label, graph, roots, files, hist, once, signatures):
    # Work on physically reachable pairs, comparing two actual instrument outputs.
    vertices = set(roots.values())
    queue = list(vertices)
    for v in queue:
        for w in graph[v]:
            if w not in vertices:
                vertices.add(w)
                queue.append(w)
    g = {v: graph[v] for v in vertices}
    rank = peel(g)
    hide = {format(m, "04b"): {v for v in g if same_read(*v, format(m, "04b"))} for m in range(16)}
    front = {v: {v} for v in set(roots.values())}
    weights = Counter(roots.values())
    for r in files["graphs"][label]:
        d = int(r["delay"])
        edges = set().union(*front.values())
        require(len(edges) == int(r["edges"]))
        cert = [int(x, 4) for x in r["ones_or_odd_cycle"].split()]
        if r["bipartite"] == "1":
            require(all((a in cert) != (b in cert) for a, b in edges))
        else:
            require(len(cert) % 2 == 0 and cert[0] == cert[-1])
            require(all(pair(a, b) in edges for a, b in zip(cert, cert[1:])))
        for a, b in edges:
            signatures[d].add("".join(str((int(i)+int(j))%2) for i,j in zip(load(a),load(b))))
        for mask, allowed in hide.items():
            for v, reached in front.items():
                hit = reached & allowed
                if hit:
                    once[d, mask][0] += weights[v]
                    if any(rank[w] == -1 for w in hit):
                        once[d, mask][1] += weights[v]
        front = {v: set().union(*(g[w] for w in reached)) for v, reached in front.items()}

    for k in (1, 2, 3):
        for mask, allowed in hide.items():
            # Phase = number of transitions still needed up to the next reading.
            expanded = {(v, s): {(w, k if s == 1 else s-1) for w in g[v] if s > 1 or w in allowed}
                        for v in g for s in range(1, k+1)}
            delays = peel(expanded)
            for s in range(1, k+1):
                for v, n in weights.items():
                    hist[k, s, mask][delays[v, s]] += n
    powers_check(g, roots, hide["1100"], files["powers"][label])


def powers_check(graph, roots, hidden, records):
    # Boolean matrix powers by squaring with indexed sets, independent of linear stepping.
    keys = sorted(graph)
    index = {v: i for i, v in enumerate(keys)}
    adj = tuple(frozenset(index[w] for w in graph[v]) for v in keys)
    allow = {index[v] for v in hidden}
    identity = tuple(frozenset([i]) for i in range(len(keys)))

    def compose(left, right):
        return tuple(frozenset().union(*(right[i] for i in row)) for row in left)

    def power(k):
        value, step = identity, adj
        while k:
            if k & 1:
                value = compose(value, step)
            step = compose(step, step)
            k >>= 1
        return value

    after_two = power(2)
    require(power(13) == power(11))
    found, even = {}, None
    for i, row in enumerate(records, 1):
        mat = power(i)
        require(i == int(row["interval"]) and sum(map(len, mat)) == int(row["edges"]))
        require(found.get(mat, 0) == int(row["same_as"]))
        found.setdefault(mat, i)
        # Remove vertices that can no longer reach another hidden vertex.
        reduced = {v: mat[v] & allow for v in allow}
        survive = {v for v, r in peel(reduced).items() if r < 0}
        cases = {load(x)+"."+str(u) for (x,u), v in roots.items() if after_two[index[v]] & survive}
        require(cases == set(row["before.input"].split()) and len(cases) == int(row["persistent"]))
        require(len(survive) == int(row["surviving_pairs"]))
        if i % 2:
            require(not cases)
        elif even is None:
            even = cases
        else:
            require(even == cases)
    require(int(records[-1]["same_as"]) in range(1, len(records)))


def all_sensors(hist, once, signatures, instant):
    for r in rows("single"):
        key = int(r["delay"]), r["mask"]
        require(once[key] == [int(r["unresolved"]), int(r["persistent"])])
    for r in rows("periodic"):
        key = int(r["period"]), int(r["first"]), r["mask"]
        values = hist[key]
        values[0] += instant
        require(values[-1] == int(r["persistent"]) and max(values) == int(r["max_finite"]))
        require([values[i] for i in range(max(values)+1)] == list(map(int, r["wait_histogram"].split())))
        require(sum(values.values()) == 14732)
    for r in rows("cover"):
        seen = signatures[int(r["delay"])]
        require(seen == set(r["differences"].split()))
        invisible = {format(m, "04b"): {s for s in seen if (int(s, 2) & m).bit_count() % 2 == 0}
                     for m in range(16)}
        require({m for m in invisible if not invisible[m]} == set(r["universal"].split()))
        need = int(r["minimum"])
        for k in range(need):
            require(all(set(seen).intersection(*(invisible[m] for m in combo))
                        for combo in combinations(invisible, k)))
        chosen = r["first_cover"].split()
        require(len(chosen) == need and not set(seen).intersection(*(invisible[m] for m in chosen)))


def audit():
    files = {n: by_layout(n) for n in ("reachable", "events", "net_groups", "witnesses",
                                       "alias", "graphs", "powers")}
    hist = defaultdict(Counter)
    once, signatures = defaultdict(lambda: [0, 0]), defaultdict(set)
    size = active = groups = 0
    for c in LAYOUTS:
        table, paths = line(c)
        graph, depth, classes = product_graph(table)
        roots = evidence(table, paths, files, c, graph, depth, classes)
        sensor_check(c, graph, roots, files, hist, once, signatures)
        size += 4 * len(table)
        active += len(roots)
        groups += len(files["net_groups"][c])
    require((size, active, groups) == (14732, 3576, 9389))
    all_sensors(hist, once, signatures, size - active)
    print("Packed-state check: 14732 events, 9389 engine projections, 486 graphs, 192 sensors, all periods")


if __name__ == "__main__":
    audit()
