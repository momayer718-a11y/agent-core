"""Independent audits. No imports from the experiment programs."""
from collections import Counter
from csv import DictReader
from fractions import Fraction
from itertools import combinations, permutations, product
from math import comb
from pathlib import Path


def read(name):
    with Path(name).open(encoding="utf-8", newline="") as stream:
        yield from DictReader(stream)


def fields(row, keys):
    return tuple(int(row[k]) for k in keys.split())


def matrices():
    for row in read("totals.csv"):
        p, d, count, graphs = fields(row, "p d matrices labelled")
        # Count regular matrices by progressively filling column capacities.
        counts = {(0,)*p: 1}
        for _ in range(p):
            nxt = Counter()
            for columns, v in counts.items():
                for part in combinations(range(p), d):
                    new = tuple(y + (i in part) for i, y in enumerate(columns))
                    if max(new) <= d:
                        nxt[new] += v
            counts = nxt
        assert count == counts[(d,)*p] and graphs == count**3
    raw = connected = gap = 0
    for row in read("classes.csv"):
        p, d, a, b, c, weight, conn, split, erase = fields(row, "p d A Bmat C weight connected B E")
        raw += weight
        connected += weight*conn
        gap += weight*conn*(erase > split)
        rooms = [int(x) for x in row["partition"].split(".")]
        assert len(rooms) == split and sum(rooms) == (1 << (3*p))-1
        assert sum(r.bit_count() for r in rooms) == 3*p
        for i in range(3*p):
            layer, j = divmod(i, p)
            matrix = (a, b, c)[layer]
            dest = (matrix >> (j*p)) & ((1 << p)-1)
            next_layer = (layer+1) % 3
            room, = [r for r in rooms if r & (1 << i)]
            assert dest & (room >> (p*next_layer))
        if p == 3 and d == 2:
            inv = 0
            for mat in (a, b, c):
                # Read the positions of all three absent entries explicitly.
                missing = [j for i in range(3) for j in range(3) if not (mat >> (3*i+j)) & 1]
                assert sorted(missing) == [0, 1, 2]
                inv += sum(i > j for i, j in combinations(missing, 2))
            assert split == 3 - inv % 2 and erase == 3
    assert (raw, connected, gap) == (757092, 746468, 343980)


def neighbors(n, pairs):
    adj = [set() for _ in range(n)]
    for a, b in pairs:
        adj[a].add(b)
        adj[b].add(a)
    return adj


def initial_graphs():
    ans = {}
    for tag, final in zip("abc", [238, 245, 371]):
        pairs = []
        for part, mat in enumerate((238, 238, final)):
            binary = f"{mat:09b}"[::-1]
            for row in range(3):
                for col in range(3):
                    if binary[3*row+col] == "1":
                        pairs.append((3*part+row, 3*((part+1) % 3)+col))
        ans[tag] = neighbors(9, pairs)
    ans["line"] = neighbors(9, zip(range(8), range(1, 9)))
    ans["grid"] = neighbors(9, [(i, j) for i, j in combinations(range(9), 2)
                                if abs(i//3-j//3)+abs(i % 3-j % 3) == 1])
    ans["six"] = neighbors(6, [(0, 1), (0, 2), (1, 2), (0, 3), (1, 3),
                               (1, 4), (2, 4), (0, 5), (2, 5)])
    return ans


def from_heights(adj):
    """Generate precisely the flat starts up to global rotation, without simulating."""
    n = len(adj)
    order = [0]
    while len(order) < n:
        candidates = set().union(*(adj[i] for i in order))-set(order)
        order.append(min(candidates))
    before = [set(order[:k]) & adj[v] for k, v in enumerate(order)]
    vector = [0]*n

    def extend(k):
        if k == n:
            yield tuple(vector)
            return
        u = order[k]
        values = [vector[v] for v in before[k]]
        for val in range(max(values)-1, min(values)+2):
            vector[u] = val
            yield from extend(k+1)

    yield from extend(1)


def initial_audit():
    graphs = initial_graphs()
    dying = {tag: {tuple(v % 3 for v in height) for height in from_heights(nbr)}
             for tag, nbr in graphs.items()}
    count = Counter()
    totals = Counter()
    for name in ("starts_regular.csv", "starts_other.csv"):
        for row in read(name):
            tag = row["graph"]
            a = graphs[tag]
            state = tuple(map(int, row["initial"]))
            relative = tuple((v-state[0]) % 3 for v in state)
            # Simultaneously remove all vertices whose support is gone.
            alive = {i: {j for j in adjacent if (state[j]-state[i]) % 3 == 1}
                     for i, adjacent in enumerate(a)}
            while True:
                keys = set(alive)
                lost = {i for i in keys if not (alive[i] & keys)}
                if not lost:
                    break
                for i in lost:
                    del alive[i]
            label = "full" if alive else ("still" if relative in dying[tag] else "slow")
            assert label == row["outcome"]
            if alive:
                # Minimum cost of a walk of each length. No actual colors are updated.
                costs = [[(j, (1+state[i]-state[j]) % 3) for j in adj | {i}]
                         for i, adj in enumerate(a)]
                amount = [0]*len(a)
                for t in range(len(a)**2*2):
                    nxt = [min(fee+amount[j] for j, fee in choices) for choices in costs]
                    if nxt == amount:
                        break
                    amount = nxt
                else:
                    raise AssertionError("no stable cost vector")
                assert t == int(row["preperiod"]) and sum(amount) == int(row["lost_sum"])
            count[tag] += 1
            totals[label] += 1
    assert all(count[k] == 3**len(v) for k, v in graphs.items())
    assert totals == dict(full=49806, slow=17310, still=32028)
    for r in read("late.csv"):
        k, length, measured, maximum, total = fields(r, "k L measured max_loss total_loss")
        assert measured == (2*k+1)*length-1
        assert maximum == 2*k+1 and total == k*(k+1)+(length-1)*(2*k+1)


def probing():
    rows = list(read("probe.csv"))
    for r in rows:
        assert not any(fields(r, "cut_fail triangle_fail changed slip_error missing extra wiring_error"))
    assert sum(int(r["drives"]) for r in rows) == 328779
    incoming = [Counter() for _ in rows]
    for r in read("responses.csv"):
        case, i, j, mask = fields(r, "case first second waited")
        for v in range(3*int(rows[case]["p"])):
            if mask >> v & 1:
                incoming[case][v] += (1 << i) | (1 << j)
    for r, answers in zip(rows, incoming, strict=True):
        p, a, b, c = fields(r, "p A Bmat C")
        for i in range(3*p):
            role, k = divmod(i, p)
            block = (a, b, c)[role]
            dest = (block >> (k*p)) & ((1 << p)-1)
            assert answers[i] == 2 * (dest << (((role+1) % 3)*p))
    for r in read("bounds.csv"):
        q, power, short, lo, hi = fields(r, "q log2p short_cap E_lower B_upper")
        p = 2**power
        assert 8*2**(6*(power+1)) <= 2**min(3*p//8, 6*(power+1)+4)
        assert short == 4*sum(8**i for i in range(1, q+1))
        assert lo >= p//128 and hi*(q+1) <= 2*p


def contact():
    records = {(int(r["n"]), int(r["graph"]), int(r["v"]), int(r["u"])): r
               for r in read("oriented.csv")}
    total = Counter()
    distribution = Counter()
    representatives = 0
    for r in read("contact_classes.csv"):
        n, mask, weight = fields(r, "n graph weight")
        pairs = [p for j, p in enumerate(combinations(range(n), 2)) if mask >> j & 1]
        adj = neighbors(n, pairs)
        lifts = list(from_heights(adj))
        assert 3*len(lifts) == int(r["cold"])
        total[n] += weight
        representatives += 3*len(lifts)*len(pairs)
        regular = 3*len(lifts)*len(pairs)
        for a, b in pairs:
            # Enumerate simple paths avoiding the edge, independently of breadth-first search.
            remaining = sorted(set(range(n))-{a, b})
            shortest = None
            for k in range(1, len(remaining)+1):
                if any(all(v in adj[u] for u, v in zip((a,)+part, part+(b,)))
                       for part in permutations(remaining, k)):
                    shortest = k+2
                    break
            for v, u in ((a, b), (b, a)):
                data = records[n, mask, v, u]
                assert data["g"] == (str(shortest) if shortest else "")
                valid = [h for h in lifts if h[u] == h[v]+1
                         and all(h[z] <= h[v] for z in adj[v]-{u})
                         and max(h[z] for z in adj[u]) > h[u]]
                assert int(data["slips"]) == 3*len(valid)
                first = min(("".join(str(t % 3) for t in h) for h in valid), default="")
                assert data["first"] == first
                if valid and shortest:
                    distribution[n, Fraction(3, shortest)] += weight*3*len(valid)
                    regular -= 3*len(valid)
        distribution[n, Fraction(0)] += regular*weight
    previous = [0, 1, 1]
    for n in range(3, 7):
        expected = 2**comb(n, 2) - sum(comb(n-1, i-1)*previous[i]*2**comb(n-i, 2)
                                        for i in range(1, n))
        previous.append(expected)
        assert total[n] == expected
    assert representatives == 340671
    assert distribution == {(int(r["n"]), Fraction(int(r["numerator"]), int(r["denominator"]))):
                            int(r["trials"]) for r in read("speeds.csv")}
    assert sum(distribution.values()) == 77559441


def by_edges(x, edges):
    """Determine who advances by scanning unordered pairs, with no adjacency masks."""
    moving = set()
    for i, j in edges:
        diff = (x[j]-x[i]) % 3
        if diff:
            moving.add(i if diff == 1 else j)
    return tuple((v+(i in moving)) % 3 for i, v in enumerate(x))


def small_traces():
    treatments = {"none": {}, "early": {1: (0, 1)}, "late": {2: (0, 1)}, "leaf": {1: (1, 3)}}
    states = {}
    for row in read("switch.csv"):
        tag = row["schedule"]
        t = int(row["tick"])
        edges = {(0, 1), (1, 2), (2, 0), (1, 3)} - {treatments[tag].get(t)}
        x = by_edges(states[tag, t-1], edges) if t else (0, 1, 0, 2)
        assert tuple(map(int, row["state"])) == x
        states[tag, t] = x
    assert len(states) == 40
    assert all(states[tag, 3] == (2,)*4 for tag in ("none", "late", "leaf"))
    assert states["early", 2] == states["early", 5] == states["early", 8]
    six, = [r for r in read("starts_other.csv") if r["graph"] == "six" and r["initial"] == "012201"]
    assert fields(six, "B E") == (1, 2)
    a = initial_graphs()["six"]
    x = tuple(map(int, six["initial"]))
    trios = [t for t in combinations(range(6), 3)
             if all(j in a[i] for i, j in combinations(t, 2)) and len({x[i] for i in t}) == 3]
    assert trios == [(0, 1, 2), (0, 1, 3), (0, 2, 5), (1, 2, 4)]
    assert all(set(t) & set(u) for t, u in combinations(trios, 2))
    assert not set.intersection(*map(set, trios))
    assert all({0, 1} & set(t) for t in trios)
    tails = list(read("tails.csv"))
    assert len(tails) == 28
    for g, row in enumerate(tails, 3):
        assert fields(row, "g same_counts first_difference cut") == (g, int(g >= 4), g-1, 0)
        assert Fraction(row["speed"]) == Fraction(3, g) and Fraction(row["tree_speed"]) == 0


def physical(row, history):
    """Read block counts and reconstruct each contact schedule independently."""
    n, six, four, three, leaves, off = fields(row, "n six four three leaves off")
    assert leaves == six+three and 6*six+4*four+3*three <= n
    spans = [6]*six + [4]*four + [3]*three
    base = 0
    keep = [[] for _ in history[1:]]
    extra = []
    for span in spans:
        if span >= 4:
            keep[0].append((base, base+1))
        if span == 6:
            keep[0].append((base+1, base+2))
        if span != 4:
            extra.append((base+1, n+len(extra)))
            keep[-1].append(extra[-1])
        base += span
    assert off == len(keep)*(n+leaves)-sum(map(len, keep))
    for i, pairs in enumerate(keep):
        assert by_edges(history[i], pairs) == history[i+1]
    all_pairs = [(i, (i+1) % n) for i in range(n)] + extra
    # In a flat start each vertex eventually takes the maximum height.
    # Time to stillness equals greatest distance to the closest maximum.
    x = history[0]
    assert len(x) == n+leaves
    lifted = [x[0]]
    for i, j in all_pairs:
        value = lifted[i] + (0, 1, -1)[(x[j]-x[i]) % 3]
        if j == 0:
            assert value == lifted[j]
        else:
            assert j == len(lifted)
            lifted.append(value)
    largest = max(lifted)
    adj = neighbors(len(x), all_pairs)
    seen = frontier = {i for i, h in enumerate(lifted) if h == largest}
    depth = 0
    while len(seen) != len(x):
        frontier = set().union(*(adj[i] for i in frontier))-seen
        assert frontier
        seen = seen | frontier
        depth += 1
    assert depth == int(row["natural_lead"])


def launch():
    for r in read("ideal.csv"):
        n, w, one, many = fields(r, "n w one many")
        assert one == max(0, 4*w-n) and many == max(0, 2*w-n//2)
    cases = 0
    for r in read("launch.csv"):
        n, goal, shots, cost = fields(r, "n goal rounds S")
        history = [tuple(map(int, r[k])) for k in ("start", "first", "second") if r[k]]
        assert len(history) == shots+1
        physical(r, history)
        expense = 0
        for x, y in zip(history, history[1:]):
            for j in range(n):
                if y[j] == x[j]:
                    continue
                assert y[j] == (x[j]+1) % 3
                if y[j] not in (x[(j-1) % n], x[(j+1) % n]):
                    expense += 1
        for row, w in ((history[0], 0), (history[-1], goal)):
            signs = [(row[(i+1) % n]-row[i]) % 3 for i in range(n)]
            assert signs.count(1)-signs.count(2) == 3*w
        assert expense == cost == max(0, 4*goal-n if shots == 1 else 2*goal-n//2)
        assert Fraction(r["speed"]) == Fraction(3*goal, n)
        assert not int(r["cut"]) and not int(r["error"])
        cases += 1
    assert cases == 2846


def leaf_closure():
    """Check every legal outgoing action and the recorded shortest-path witnesses."""
    labels = {}
    for r in read("reuse_states.csv"):
        n, idx = fields(r, "n idx")
        cert = None if r["reached"] == "0" else fields(r, "S steps")
        parent = None if not r["parent"] else fields(r, "parent action")
        word = (0,)+tuple((idx // 3**i) % 3 for i in range(n))
        labels[n, word] = (idx, cert, parent)
    transitions = 0
    for n in (3, 6, 9):
        assert sum(m == n for m, _ in labels) == 3**n
        from_parent = set()
        needs_parent = set()
        winners = []
        for (m, x), (idx, label, parent) in labels.items():
            if m != n:
                continue
            diffs = [(x[(j+1) % n]-x[j]) % 3 for j in range(n)]
            if diffs.count(1) == diffs.count(2):
                assert label == (0, 0) and parent is None
            elif label is not None:
                needs_parent.add(idx)
            if label is None:
                continue
            if diffs.count(1) == n:
                winners.append(label)
            able = [j for j in range(n) if diffs[j] == 1 or diffs[j-1] == 2]
            help_only = x[n] == 1 and 0 not in able
            if help_only:
                able.append(0)
            if x[n] == 2:
                able.append(n)
            for flags in product((0, 1), repeat=len(able)):
                y = list(x)
                mask = 0
                for j, move in zip(able, flags):
                    if move:
                        y[j] = (x[j]+1) % 3
                        mask |= 1 << j
                key = tuple((value-y[0]) % 3 for value in y)
                dest, bound, witness = labels[n, key]
                possible = label[0]+int(help_only and mask & 1), label[1]+1
                assert bound is not None and bound <= possible
                if witness == (idx, mask):
                    assert possible == bound
                    from_parent.add(dest)
                transitions += 1
        assert from_parent == needs_parent
        assert min(winners, default=None) == {3: (1, 1), 6: (1, 2), 9: None}[n]
    assert transitions == 149+13079+1106197
    return transitions


def run():
    matrices()
    initial_audit()
    probing()
    contact()
    small_traces()
    launch()
    return leaf_closure()


if __name__ == "__main__":
    print("verified outgoing choices", run())
