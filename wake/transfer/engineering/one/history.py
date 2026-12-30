"""Reachable observations, distinguishing suffixes and a proposed boundary rule."""

from collections import Counter, defaultdict
from pathlib import Path

from boundary import advance
from service import LAYOUTS, INPUTS, Plant, Futures, digits, csv
from warm import layout_pairs, layer

FILES = ("formula", "suffix", "suffix_witness", "memory_limit")
MODES = ("stock", "last1", "last2", "last3", "sum3")


def augmented(p, c):
    root = (p.start[c], (0, 0, 0))
    known = {root}
    stack = [root]
    while stack:
        i, h = stack.pop()
        for u in INPUTS:
            target = (p.advance[i][u], (*h[1:], p.report[i][u]))
            if target not in known:
                stack.append(target)
                known.add(target)
    return sorted(known)


def tally(history):
    return sum(y >> 1 for y in history), sum(y & 1 for y in history)


def formula(p, c, states):
    errors = Counter()
    first = ()
    for i, h in states:
        for u in INPUTS:
            y, q, memory = advance(sum(c), p.stock[i], h, u)
            actual = p.report[i][u]
            if y != actual:
                errors[y ^ actual] += 1
                if not first:
                    first = digits(p.states[i][1]), digits(h), u, actual, y
            else:
                assert memory == (*h[1:], actual) and q == p.stock[p.advance[i][u]]
    return (digits(c), len(states), 4 * len(states), errors.total(), errors[2], errors[1], errors[3],
            *(first or ("-",) * 5))


def classify(p, truth, c, d, states, witnesses):
    # History-sensitive denominators count each reachable (occupancy, history)
    # once, even if numerous request prefixes arrive there.
    counts = [0] * len(MODES)
    failures = [0] * len(MODES)
    endpoints = [set() for _ in MODES]
    right = defaultdict(list)
    for j, g in states[d]:
        right[p.stock[j]].append((j, g, tally(g)))
    for i, h in states[c]:
        q = p.stock[i]
        if not 0 < q < sum(c):
            continue
        a = tally(h)
        for j, g, b in right[q]:
            tests = (True, h[-1] == g[-1], h[1:] == g[1:], h == g, a == b)
            for n, allowed in enumerate(tests):
                if not allowed:
                    continue
                counts[n] += 1
                if truth.kind[i] == truth.kind[j]:
                    continue
                failures[n] += 1
                endpoints[n].add((i, j))
                key = (layer(c, d)[1], MODES[n])
                candidate = (c, d, i, j, h, g)
                if key not in witnesses or candidate < witnesses[key]:
                    witnesses[key] = candidate
    rows = [(digits(c), digits(d), layer(c, d)[1], mode, counts[n], counts[n] - failures[n],
             failures[n], len(endpoints[n])) for n, mode in enumerate(MODES)]
    return rows, endpoints


def suffix_limit(p, truth, c, d, endpoints):
    # The vertices are inventory-matched reachable pairs that have different futures.
    # The directed edge labels are simultaneous actual receipts and deliveries.
    bad = endpoints[0]
    edges = defaultdict(list)
    for i, j in sorted(bad):
        for y in INPUTS:
            if p.report[i][y] != y or p.report[j][y] != y:
                continue
            after = p.advance[i][y], p.advance[j][y]
            if after in bad:
                edges[i, j].append((y, after))
    paths = {v: (v, ()) for v in bad}
    sizes = []
    needed = 0
    start = stop = None
    word = ()
    while paths:
        if needed < 4:
            assert set(paths) == endpoints[needed]
        sizes.append(len(paths))
        next_paths = {}
        for v, (source, seq) in paths.items():
            for letter, dest in edges[v]:
                value = source, seq + (letter,)
                if dest not in next_paths or value < next_paths[dest]:
                    next_paths[dest] = value
        assert next_paths.keys() <= paths.keys()
        if not next_paths:
            (start, word), stop = min((val, v) for v, val in paths.items())
            needed += 1
            break
        if next_paths.keys() == paths.keys():
            # A nonempty fixed point contains a repeatable cycle.
            prev = {}
            for v in sorted(paths):
                for letter, dest in edges[v]:
                    if dest in paths:
                        prev.setdefault(dest, (v, letter))
            v = min(paths)
            seen, trail = {}, []
            while v not in seen:
                seen[v] = len(trail)
                v, y = prev[v]
                trail.append(y)
            word = tuple(reversed(trail[seen[v]:]))
            start = stop = v
            needed = -1
            break
        paths = next_paths
        needed += 1
    sizes.extend([sizes[-1] if needed == -1 else 0] * max(0, 6 - len(sizes)))
    assert sizes[:4] == [len(x) for x in endpoints[:4]]
    witness = ("-",) * 6
    if start is not None:
        i, j = start
        a, log1 = p.run(i, word)
        b, log2 = p.run(j, word)
        assert log1 == log2 == bytes(word) and (a, b) == stop
        follow = truth.witness(a, b)
        assert follow
        witness = (digits(p.states[i][1]), digits(p.states[j][1]), digits(word) or "-",
                   digits(p.states[a][1]), digits(p.states[b][1]), digits(follow))
    return (digits(c), digits(d), layer(c, d)[1], needed, *sizes[:6], *witness)


def records():
    p = Plant()
    truth = Futures(p)
    states = {c: augmented(p, c) for c in LAYOUTS}
    equation = [("layout", "reachable", "transitions", "errors", "only_receive", "only_give", "both",
                 "first_load", "recent", "request", "real", "computed")]
    equation.extend(formula(p, c, states[c]) for c in LAYOUTS)
    suffix = [("left", "right", "type", "test", "pairs", "safe", "unsafe", "unsafe_occupancies")]
    limits = [("left", "right", "type", "necessary", *(f"bad{k}" for k in range(6)),
               "start_a", "start_b", "common", "end_a", "end_b", "separator")]
    examples = [("type", "test", "left", "right", "load_a", "load_b", "recent_a", "recent_b",
                 "separator", "out_a", "out_b")]
    witnesses = {}
    for c, d in layout_pairs(p, truth):
        if c == d:
            continue
        rows, endpoints = classify(p, truth, c, d, states, witnesses)
        suffix.extend(rows)
        limits.append(suffix_limit(p, truth, c, d, endpoints))
    for key, (c, d, i, j, h, g) in sorted(witnesses.items()):
        word = truth.witness(i, j)
        examples.append((*key, digits(c), digits(d), digits(p.states[i][1]), digits(p.states[j][1]),
                         digits(h), digits(g), digits(word), digits(p.run(i, word)[1]),
                         digits(p.run(j, word)[1])))
    return csv(equation), csv(suffix), csv(examples), csv(limits)


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        Path(name + ".csv").write_text(data, encoding="utf-8")
