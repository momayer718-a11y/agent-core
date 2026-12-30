"""One invisible source column. Compute minimum delayed observations by distance.

This is a study on valid synthetic histories, separate from the engineering API.
The solver receives no wiring, candidate list, or completions.
"""

from collections import Counter, defaultdict, deque
from csv import writer
from io import StringIO
from itertools import combinations


def shortest(edges, start, end):
    """Shortest path, ties by sorted list of historical row numbers."""
    graph = defaultdict(list)
    for i, a, b in edges:
        graph[a].append((i, b))
        graph[b].append((i, a))
    best = {start: ()}
    queue = deque([start])
    while queue:
        a = queue.popleft()
        if a == end:
            return best[a]
        for i, b in graph[a]:
            via = tuple(sorted(best[a]+(i,)))
            if b not in best:
                best[b] = via
                queue.append(b)
            elif len(via) == len(best[b]) and via < best[b]:
                # All parents are processed before b is popped.
                best[b] = via
    raise ValueError("no path between query terminals")


def recover(jobs, visible_rows):
    """Return projected codes, branch names, endpoint offsets, and tree count."""
    graph = defaultdict(list)
    for (a, b), marks in zip(jobs, visible_rows, strict=True):
        graph[a].append((b, marks))
        graph[b].append((a, marks))
    codes = {0: 0}
    queue = [0]
    for a in queue:
        for b, marks in graph[a]:
            if b not in codes:
                codes[b] = codes[a] ^ marks
                queue.append(b)
    s = len(jobs)
    counts = Counter(codes.values())
    assert len(codes) == s+1 and len(counts) == s
    root, = (w for w in counts if counts[w] == 2)
    ends = sorted(i for i in codes if codes[i] == root)
    # Every projected distance-one pair is an edge of the contracted tree.
    adjacent = defaultdict(list)
    for w, v in combinations(counts, 2):
        if (w ^ v).bit_count() == 1:
            adjacent[w].append(v)
            adjacent[v].append(w)
    branch = {root: root}
    queue = [root]
    for w in queue:
        for v in adjacent[w]:
            if v not in branch:
                branch[v] = v if w == root else branch[w]
                queue.append(v)
    assert set(branch) == set(counts)
    groups = {i: branch[w] for i, w in codes.items()}
    offset = {i: int(i == ends[1]) for i in codes}
    return codes, groups, offset, 1 << len(adjacent[root])


def predict(jobs, recovered, hidden, query, failed):
    """State, allowed-chain rows, unrestricted rows, and a known parity offset."""
    codes, group, offset, _ = recovered
    x, y = query
    known = codes[x] ^ codes[y]
    if known & ~(1 << failed):
        return "online", (), (), 0
    if not known:
        return ("offline" if hidden == failed else "online"), (), (), 0
    # Here exactly the failed bit was visible. Only the hidden bit could help.
    assert known == 1 << failed and hidden != failed
    if group[x] == group[y]:
        return ("online" if offset[x] ^ offset[y] else "offline"), (), (), 0
    old = [(i, a, b) for i, (a, b) in enumerate(jobs)]
    allowed = set(shortest(old, x, y))
    folded = [(i, group[a], group[b]) for i, a, b in old]
    local = shortest([edge for edge in folded if edge[0] in allowed], group[x], group[y])
    anywhere = shortest(folded, group[x], group[y])
    return "ambiguous", local, anywhere, offset[x] ^ offset[y]


def decode(jobs, recovered, bits, selected, bias):
    """Predict live-copy presence from the selected delayed entries only."""
    offset = recovered[2]
    for i in selected:
        a, b = jobs[i]
        bias ^= bits[i] ^ offset[a] ^ offset[b]
    return bool(bias)


def table(header, rows):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    out.writerow(header.split())
    out.writerows(rows)
    return buf.getvalue()


def check_prior(n):
    """Audit every whole-column history against explicit candidate trees."""
    from audit_routes import setup, truths
    from audit_restore import chain_cells, separate

    s = n-1
    jobs, queries = (tuple(tuple(map(int, pair)) for pair in items) for items in setup(n))
    # The independent cut checker labels nodes with single characters.
    allowed = [chain_cells(n, query) for query in setup(n)[1]]
    old = [(i, x, y) for i, (x, y) in enumerate(jobs)]
    for query, permit in zip(queries, allowed, strict=True):
        chain = shortest(old, *query)
        assert permit == sum(((1 << s)-1) << (i*s) for i in chain)
    instances = truths(n)
    rows = []
    for h in range(s):
        mask = sum(1 << (s*i+h) for i in range(s))
        buckets = defaultdict(list)
        for raw, future in instances.values():
            buckets[raw & ~mask].append((raw, future))
        counts = Counter()
        for v, candidates in buckets.items():
            history = [(v >> (s*i)) & ((1 << s)-1) for i in range(s)]
            info = recover(jobs, history)
            assert info[3] == len(candidates)
            for j, query in enumerate(queries):
                for f in range(s):
                    state, local, free, bias = predict(jobs, info, h, query, f)
                    bad = [raw for raw, paths in candidates if paths[j] == 1 << f]
                    good = [raw for raw, paths in candidates if paths[j] != 1 << f]
                    expected = "online" if not bad else "offline" if not good else "ambiguous"
                    assert state == expected, (n, h, v, query, f)
                    counts[state] += 1
                    counts["trials"] += 1
                    if state == "ambiguous":
                        for choice, permit in ((local, mask & allowed[j]), (free, mask)):
                            restored = sum(1 << (i*s+h) for i in choice)
                            assert restored == separate(permit, bad, good), (
                                n, h, v, query, f, choice, permit, restored)
                            for raw, paths in candidates:
                                bits = {i: (raw >> (s*i+h)) & 1 for i in choice}
                                assert decode(jobs, info, bits, choice, bias) == (paths[j] != 1 << f)
                                counts["decoded"] += 1
                        counts["local"] += len(local)
                        counts["free"] += len(free)
                        counts["improved"] += int(len(free) < len(local))
        rows.append((n, h, len(buckets), *(counts[k] for k in (
            "trials", "online", "offline", "ambiguous", "local", "free", "improved", "decoded"))))
    assert sum(r[2] for r in rows) == {4: 108, 5: 3840}[n]
    assert sum(r[3] for r in rows) == {4: 972, 5: 92160}[n]
    return rows


def check_family(k):
    """Use actual traversals for every attachment and group every subset by value."""
    from worlds import marks

    order = (0, *range(2, k+2), 1)
    jobs = tuple(zip(order, order[1:]))
    query = (0, k+1)
    failed = k
    visible = None
    labels = {}
    for attachment in range(1 << k):
        edges = [(0, 1)]+[(attachment >> i & 1, 2+i) for i in range(k)]
        *rows, future = marks(edges, (*jobs, query))
        current = tuple(value & ~1 for value in rows)
        if visible is None:
            visible = current
        assert current == visible
        bits = sum((word & 1) << i for i, word in enumerate(rows))
        assert bits not in labels
        labels[bits] = bool(future & ~(1 << failed))
    assert len(labels) == 1 << k and sum(labels.values()) == 1 << (k-1)
    info = recover(jobs, visible)
    assert info[3] == len(labels)
    state, local, free, bias = predict(jobs, info, 0, query, failed)
    assert state == "ambiguous"
    for choice in (local, free):
        for bits, actual in labels.items():
            shown = {i: bits >> i & 1 for i in choice}
            assert decode(jobs, info, shown, choice, bias) == actual

    feasible = []
    for mask in range(1 << (k+1)):
        # Do not stop at the first collision. Test every subset on every tree.
        pos = {bits & mask for bits, value in labels.items() if value}
        neg = {bits & mask for bits, value in labels.items() if not value}
        if pos.isdisjoint(neg):
            feasible.append(mask)
    on_chain = [mask for mask in feasible if not mask & (1 << k)]
    assert on_chain == [(1 << k)-1] and local == tuple(range(k))
    assert [mask for mask in feasible if mask.bit_count() == 1] == [1 << k] and free == (k,)
    return (k, len(labels), 1 << (k+1), len(labels) << (k+1),
            len(on_chain), len(feasible), len(local), len(free))


def outputs():
    rows = check_prior(4)+check_prior(5)
    family = [check_family(k) for k in range(2, 11)]
    return {
        "distance.csv": table("n hidden histories trials online offline ambiguous local_cost "
                              "unrestricted_cost improved decoded", rows),
        "family.csv": table("leaves trees subsets tree_subset_pairs sufficient_local "
                            "sufficient_all local_min unrestricted_min", family),
    }


if __name__ == "__main__":
    for name, data in outputs().items():
        print(name)
        print(data, end="")
