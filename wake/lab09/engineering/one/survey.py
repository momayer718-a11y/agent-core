"""Primary enumeration and the two-arm construction. Tables are returned in memory."""

from collections import Counter
from csv import writer
from io import StringIO
from itertools import combinations

from routes import Search, Terrain, representatives, spread

FIELDS = ("graphs worlds local_miss impossible_worlds drop_failed majority_final "
          "count_holds_final prefixes enough_prefixes majority_prefix count_holds_prefix "
          "unsolved zero positive extra over_twice tight").split()
EXAMPLES = ("local_miss", "drop_failed", "majority_final", "count_holds_final",
            "majority_prefix", "count_holds_prefix", "extra", "over_twice", "tight")


def csv_text(header, rows):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    out.writerow(header.split())
    for row in rows:
        assert len(row) == len(header.split())
        out.writerow(row)
    return buf.getvalue()


def profile(t, q):
    n = t.n
    root_miss = not t.enough(1, q)
    result = Counter(graphs=1, worlds=n, local_miss=int(root_miss))
    evidence = {}
    if root_miss:
        evidence["local_miss"] = (0, 1)
    for f, read in enumerate(t.reach):
        ok = t.enough(read, q)
        if not ok:
            result["impossible_worlds"] += 1
        for key, value in (
            ("drop_failed", not ok and t.enough(read | (1 << f), q)),
            ("majority_final", not ok and 2*read.bit_count() > n),
            ("count_holds_final", ok and read.bit_count() <= n-q),
        ):
            if value:
                result[key] += 1
                evidence.setdefault(key, (f, read))
    for read in t.prefixes:
        ok = t.enough(read, q)
        result["prefixes"] += 1
        result["enough_prefixes"] += int(ok)
        assert ok or read.bit_count() <= n-q
        for key, value in (
            ("majority_prefix", not ok and 2*read.bit_count() > n),
            ("count_holds_prefix", ok and read.bit_count() <= n-q),
        ):
            if value:
                result[key] += 1
                evidence.setdefault(key, (0, read))
    return result, evidence


def first_hidden(graph, read, q):
    candidates = [sum(1 << j for j in group)
                  for group in combinations([i for i in range(len(graph)) if not read >> i & 1], q)]
    return next((s for s in sorted(candidates) if spread(graph, s & -s, s) == s), None)


def enumerate_small():
    plans, counts, witnesses = [], [], {}
    for n in range(2, 8):
        tally = {(q, unit): Counter() for q in range(2, n+1) for unit in ("class", "label")}
        for graph_id, weight, graph in representatives(n):
            t = Terrain(graph)
            for q in range(2, n+1):
                figures, details = profile(t, q)
                fixed, m, a, word, branches = Search(t, q).solve()
                fixed_words = ".".join(v or "-" for v in fixed)
                reserved = ".".join(branches)
                distances = ".".join("-" if v is None else str(len(v)-1) for v in fixed)
                gap = None if m is None else a-m
                plans.append((n, graph_id, weight, q, fixed_words, m, a, word, reserved,
                              distances, gap))
                if m is None:
                    figures["unsolved"] = 1
                elif not m:
                    figures["zero"] = 1
                    assert a == 0
                else:
                    figures["positive"] = 1
                    assert m <= a <= 3*m-1
                    for key, value in (("extra", a > m), ("over_twice", a > 2*m),
                                       ("tight", a == 3*m-1)):
                        if value:
                            figures[key] = 1
                            details[key] = (None, None)
                for key, (f, read) in details.items():
                    if key not in witnesses:
                        hidden = first_hidden(graph, read, q) if read is not None else None
                        witnesses[key] = (key, n, graph_id, q, f, read, hidden, m, a)
                for key, value in figures.items():
                    tally[q, "class"][key] += value
                    tally[q, "label"][key] += value*weight
        counts += [(n, q, unit, *(values[k] for k in FIELDS))
                   for (q, unit), values in tally.items()]
    examples = [witnesses.get(k, (k,)+(None,)*8) for k in EXAMPLES]
    return plans, counts, examples


def arms(m):
    graph = [0]*(4*m-1)
    for path in ([0, *range(1, m+1)], [0, *range(m+1, 2*m+1)], [m, 2*m],
                 [m, *range(2*m+1, 3*m)], [2*m, *range(3*m, 4*m-1)]):
        for a, b in zip(path, path[1:]):
            graph[a] |= 1 << b
            graph[b] |= 1 << a
    return graph


def width(graph, read):
    remaining = ((1 << len(graph))-1) ^ read
    best = 0
    while remaining:
        part = spread(graph, remaining & -remaining, remaining)
        best = max(best, part.bit_count())
        remaining ^= part
    return best


def pressure():
    for m in range(1, 33):
        graph = arms(m)
        q = 2*m
        target = (1 << m) | sum(1 << v for v in range(2*m, 4*m-1))
        assert target.bit_count() == q and spread(graph, 1 << m, target) == target
        left = list(range(1, m+1))
        right = list(range(m+1, 2*m+1))
        costs = []
        for f in range(len(graph)):
            known = right if f in left else left
            read = 1
            i = 0
            for j in known:
                assert j != f and graph[i] >> j & 1
                i = j
                read |= 1 << j
            assert width(graph, read) < q
            steps = left if f not in left else left[:f]+list(range(f-2, -1, -1))+right
            i, read, failed = 0, 1, False
            for j in steps:
                assert read & target == 0 and graph[i] >> j & 1
                if f and j == f:
                    assert not failed
                    failed = True
                else:
                    read |= 1 << j
                    i = j
            assert width(graph, read) < q
            costs.append(len(steps))
            yield (m, len(graph), q, f, len(known), len(steps), int(failed),
                   width(graph, read), ".".join(map(str, steps)))
        assert max(costs) == 3*m-1


def outputs():
    plans, counts, examples = enumerate_small()
    head = "n graph weight q known M A main backups distances gap"
    by_size = Counter((p[5], p[6]) for p in plans if p[5] is not None)
    labelled = Counter()
    for p in plans:
        if p[5] is not None:
            labelled[p[5], p[6]] += p[2]
    return {
        "walks_small.csv": csv_text(head, (p for p in plans if p[0] < 7)),
        "walks_7a.csv": csv_text(head, (p for p in plans if p[0] == 7 and p[3] <= 4)),
        "walks_7b.csv": csv_text(head, (p for p in plans if p[0] == 7 and p[3] > 4)),
        "costs.csv": csv_text("M A gap classes labelled",
                              ((m, a, a-m, by_size[m, a], labelled[m, a]) for m, a in sorted(by_size))),
        "counts.csv": csv_text("n q unit "+" ".join(FIELDS), counts),
        "examples.csv": csv_text("case n graph q failed read hidden M A", examples),
        "arms.csv": csv_text("m n q failed known cost stopped largest attempts", pressure()),
    }


if __name__ == "__main__":
    for name, contents in outputs().items():
        print(name, len(contents.splitlines())-1)
