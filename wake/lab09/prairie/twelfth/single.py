"""One writable bit. Label constraints and a full asynchronous graph audit."""
from collections import Counter
from itertools import product
from tables import save_new, table

LOCAL = 0b11001100


def contexts(x):
    return tuple(4*x[i-1] + 2*v + x[(i+1) % len(x)] for i, v in enumerate(x))


def labelled(t, mask, yes):
    return (t & mask) == (mask if yes else 0)


def census(n):
    counts = Counter()
    for word in product(range(2), repeat=n):
        mask = sum(1 << i for i in set(contexts(word)))
        counts[mask, sum(word)*2 > n] += 1
    for pure in (1, 0):
        for t in range(256):
            a, b = [sum(v for (mask, sign), v in counts.items()
                        if sign == side and labelled(t, mask, side)
                        and (pure or mask not in (1, 128))) for side in (1, 0)]
            yield n, pure, (1 << n) - 2*(1-pure), t, a, b, a+b, min(a, b)


def winners(rows):
    for key in sorted(set(r[:3] for r in rows)):
        block = [r for r in rows if r[:3] == key]
        for label, index in (("total", 6), ("smaller", 7), ("center", None)):
            if index is None:
                matches = [r for r in block if r[3] == LOCAL]
            else:
                top = max(r[index] for r in block)
                matches = [r for r in block if r[index] == top]
            yield (*key, label, len(matches), *min(matches)[3:])


def closed_components(graph):
    """Two graph searches. Include the implicit idle self arcs."""
    back = [[] for _ in graph]
    for v, dest in enumerate(graph):
        for w in dest:
            back[w].append(v)
    seen, ends = set(), []
    for root in range(len(graph)):
        todo = [root]
        while todo:
            v = todo.pop()
            if v < 0:
                ends.append(~v)
            elif v not in seen:
                seen.add(v)
                todo.append(~v)
                todo.extend(graph[v])
    seen.clear()
    for root in reversed(ends):
        if root in seen:
            continue
        todo, part = [root], {root}
        while todo:
            for w in back[todo.pop()]:
                if w not in part and w not in seen:
                    todo.append(w)
                    part.add(w)
        seen.update(part)
        if all(part.issuperset(graph[v]) for v in part):
            yield part
    assert len(seen) == len(graph)


def inspect(n, direction):
    """Bit i in direction is the choice at site i. Bit i in h is edge i."""
    allbits = (1 << n) - 1
    graph, seams = [], []
    for s in range(1 << n):
        h = allbits & ~(s ^ ((s >> 1) | ((s & 1) << (n-1))))
        seams.append(h)
        left = ((h << 1) & allbits) | (h >> (n-1))
        moves = []
        for i in range(n):
            b = 1 << i
            flip = (left if b & direction else h) & b
            if flip:
                moves.append(s ^ b)
        graph.append(moves)
    closed = list(closed_components(graph))
    passed = 0
    for side in (0, 1):
        for s in (s for c in closed for s in c):
            h = seams[s]
            if h.bit_count() != 1:
                break
            j = (h.bit_length()-1 + side) % n
            if graph[s] != [s ^ (1 << j)]:
                break
        else:
            passed |= 1 << side
    stopped = [h.bit_count() for h, row in zip(seams, graph) if not row]
    return passed, len(closed), len(stopped), max(stopped, default=0)


def audit(n):
    stats = [inspect(n, d) for d in range(1 << n)]
    checks = errors = 0
    for x in product(range(2), repeat=n):
        bit = 1 << int(2*sum(x) > n)
        triples = contexts(x)
        mask = sum(1 << i for i in set(triples))
        for t in range(256):
            vector = sum(((t >> v) & 1) << i for i, v in enumerate(triples))
            measured = bool(stats[vector][0] & bit)
            checks += 1
            errors += measured != labelled(t, mask, bit == 2)
    result = (n, 1 << n, 4**n, n * 4**n, sum(r[1] for r in stats),
              sum(r[0] == 2 for r in stats), sum(r[0] == 1 for r in stats),
              sum(bool(r[2]) for r in stats), sum(r[2] for r in stats),
              max(r[3] for r in stats), checks, errors)
    return result, [(n, d, *data) for d, data in enumerate(stats)]


def outputs():
    rows = [entry for n in range(3, 18, 2) for entry in census(n)]
    summaries, detail = [], []
    for n in range(3, 10, 2):
        summary, data = audit(n)
        summaries.append(summary)
        detail.extend(data)
    return {
        "labels.csv": table("n include_pure words label plus minus total smaller", rows),
        "optima.csv": table("n include_pure words score ties first plus minus total smaller",
                            winners(rows)),
        "graphs.csv": table("n vectors states clock_arcs closed only_plus only_minus "
                            "can_freeze frozen_states max_frozen_H tests mismatch", summaries),
        "vectors.csv": table("n vector passed_bitset closed frozen max_frozen_H", detail),
    }


if __name__ == "__main__":
    save_new(outputs())
