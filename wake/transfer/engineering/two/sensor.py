"""One passive parity bit, one-shot or periodic. Keep all original events."""

from collections import Counter, defaultdict, deque
from itertools import combinations
from pathlib import Path

from missing import possibilities
from plant import CODES, LAYOUTS, Line, csv, pair, ranks, text, walk

FILES = ("single", "cover", "graphs", "periodic", "alias")
DELAYS = range(6)
MASKS = range(16)
CLOCKS = tuple((k, s) for k in range(1, 4) for s in range(1, k + 1))


def bits(mask):
    return format(mask, "04b")


def signature(v):
    return sum(((n ^ m) & 1) << (3 - i) for i, (n, m) in enumerate(zip(*v)))


def visible(diff, mask):
    return (diff & mask).bit_count() % 2


def paint(edges):
    # Certificate contains either vertices with color 1, or a closed odd walk.
    adj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    color, path = {}, {}
    for x in sorted(adj):
        if x in color:
            continue
        color[x], path[x] = 0, (x,)
        queue = deque([x])
        while queue:
            a = queue.popleft()
            for b in sorted(adj[a]):
                if b not in color:
                    color[b] = color[a] ^ 1
                    path[b] = path[a] + (b,)
                    queue.append(b)
                elif color[a] == color[b]:
                    i = 0
                    while path[a][i] == path[b][i]:
                        i += 1
                    return 0, path[a][i-1:] + path[b][i-1:][::-1]
    return 1, sorted(a for a in color if color[a])


def minimum(diffs):
    valid = [bits(m) for m in MASKS if all(visible(sig, m) for sig in diffs)]
    for count in range(5):
        for checks in combinations(range(1, 16), count):
            if all(any(visible(sig, m) for m in checks) for sig in diffs):
                return " ".join(valid), count, " ".join(map(bits, checks))
    return " ".join(valid), -1, ""


def sources(line):
    roots = {}
    for x in line.states:
        for u in CODES:
            options = possibilities(line, x, u, "net")
            if len({line.kind[z] for z in options}) > 1:
                a, b = sorted(options)
                roots[x, u] = (a, b)
    return roots


def expand(front, graph):
    dest = {}
    for v, path in front.items():
        for u, w in graph[v]:
            word = path + (u,)
            if w not in dest or word < dest[w]:
                dest[w] = word
    return dest


def closure(roots, graph):
    seen = set(roots.values())
    queue = deque(seen)
    while queue:
        for u, w in graph[queue.popleft()]:
            if w not in seen:
                seen.add(w)
                queue.append(w)
    return {v: graph[v] for v in sorted(seen)}


def clock_graph(graph, k, mask):
    new = {}
    for v, successors in graph.items():
        for phase in range(k):
            p = (phase + 1) % k
            new[v, phase] = tuple((u, (w, p)) for u, w in successors
                                  if p or not visible(signature(w), mask))
    return new


def cycle(line, edges, ranks_by_phase, k, s, mask, event, v):
    x, u = event
    a = line.table[x][u][1]
    b = next(z for z in v if z != a)
    alt = next(index for index, (_, z) in enumerate(line.table[x]) if z == b)
    seen, word, p = {}, [], (-s) % k
    while (a, b, p) not in seen:
        seen[a, b, p] = len(word)
        r, (_, p) = next((r, w) for r, w in edges[pair(a, b), p] if ranks_by_phase[w] < 0)
        word.append(r)
        y, a = line.table[a][r]
        z, b = line.table[b][r]
        assert y == z and (p or not visible(signature((a, b)), mask))
    split = seen[a, b, p]
    test = line.separator(a, b)
    return (k, s, bits(mask), text(line.c), text(x), u, alt, text(word[:split]),
            text(word[split:]), text(a), text(b), text(test),
            text(walk(line.table, a, test)[1]), text(walk(line.table, b, test)[1]))


def records():
    count = 0
    diffs = defaultdict(set)
    witnesses = {}
    alias = {}
    one = defaultdict(Counter)
    repeat = defaultdict(Counter)
    graphs = [("layout", "delay", "edges", "bipartite", "ones_or_odd_cycle")]
    for c in LAYOUTS:
        line = Line(c)
        count += 4 * len(line.states)
        roots = sources(line)
        graph = closure(roots, line.graph(True))
        rank = ranks(graph)
        fronts = {event: {v: ()} for event, v in roots.items()}
        for d in DELAYS:
            pairs = {v for front in fronts.values() for v in front}
            ok, cert = paint(pairs)
            graphs.append((text(c), d, len(pairs), ok, " ".join(map(text, cert))))
            diffs[d].update(map(signature, pairs))
            for (x, u), front in fronts.items():
                paths = [(word, signature(v), rank[v] < 0) for v, word in front.items()]
                for m in MASKS:
                    missed = [(word, forever) for word, sig, forever in paths if not visible(sig, m)]
                    if missed:
                        one[d, m]["open"] += 1
                        one[d, m]["long"] += any(forever for _, forever in missed)
                        witnesses.setdefault((d, m), (text(c), text(x), u, text(min(missed)[0])))
            fronts = {event: expand(front, graph) for event, front in fronts.items()}
        for k in (1, 2, 3):
            for m in MASKS:
                edges = clock_graph(graph, k, m)
                bounds = ranks(edges)
                for s in range(1, k + 1):
                    key = k, s, m
                    repeat[key][0] += 4 * len(line.states) - len(roots)
                    for event, v in roots.items():
                        wait = bounds[v, (-s) % k]
                        repeat[key][wait] += 1
                        if wait < 0 and key not in alias:
                            alias[key] = cycle(line, edges, bounds, k, s, m, event, v)
    single = [("delay", "mask", "events", "unresolved", "persistent", "layout", "before", "input", "then")]
    cover = [("delay", "differences", "universal", "minimum", "first_cover")]
    for d in DELAYS:
        cover.append((d, " ".join(map(bits, sorted(diffs[d]))), *minimum(diffs[d])))
        for m in MASKS:
            result = one[d, m]
            single.append((d, bits(m), count, result["open"], result["long"],
                           *witnesses.get((d, m), ("",) * 4)))
    periodic = [("period", "first", "mask", "events", "persistent", "max_finite", "bound", "wait_histogram")]
    for key in sorted(repeat):
        k, s, m = key
        hist = repeat[key]
        assert sum(hist.values()) == count
        last = max(hist)
        periodic.append((k, s, bits(m), count, hist[-1], last, -1 if hist[-1] else last,
                         " ".join(str(hist[w]) for w in range(last + 1))))
    loops = [("period", "first", "mask", "layout", "before", "input", "alternative", "approach",
              "loop", "at_a", "at_b", "test", "out_a", "out_b")] + [alias[key] for key in sorted(alias)]
    return tuple(map(csv, (single, cover, graphs, periodic, loops)))


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        Path(name + ".csv").write_text(data, encoding="utf-8")
