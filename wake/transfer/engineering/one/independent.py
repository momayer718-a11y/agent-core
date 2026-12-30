"""Independent checks: packed states, joint-state searches and backward witnesses.

No generator modules are imported here. All tables are read without writing.
"""

from collections import Counter, defaultdict, deque
from csv import DictReader
from itertools import combinations, product
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = tuple("".join(t) for t in product("123", repeat=4))
ALPHABET = "0123"
CYCLES = tuple("".join(t) for t in product(ALPHABET, repeat=4))


def load(name):
    with (HERE / (name + ".csv")).open(encoding="utf-8") as stream:
        return list(DictReader(stream))


class Check:
    def __init__(self, name):
        self.name = name
        self.data = (HERE / (name + ".csv")).read_text(encoding="utf-8").splitlines()
        self.n = 1

    def row(self, *values):
        target = ",".join(map(str, values))
        if self.n >= len(self.data) or target != self.data[self.n]:
            raise ValueError(self.name, self.n, target, self.data[self.n:self.n + 1])
        self.n += 1

    def end(self, count=None):
        if self.n != len(self.data) or (count is not None and count != self.n - 1):
            raise ValueError(self.name, self.n, len(self.data), count)


def codes(x):
    return "".join(str((x >> s) & 3) for s in (6, 4, 2, 0))


def build(c):
    # Occupancy is packed into a byte, two bits per buffer.
    a, b, f, g = map(int, c)
    table = {}
    for n in range(256):
        i, j, k, m = n >> 6, n >> 4 & 3, n >> 2 & 3, n & 3
        if i > a or j > b or k > f or m > g:
            continue
        internal = n - 48 * (i > 0 and j < b) - 12 * (j > 0 and k < f) - 3 * (k > 0 and m < g)
        allowed = 2 * (i < a) + (m > 0)
        table[n] = {}
        for u in ALPHABET:
            result = allowed & int(u)
            dest = internal + (64 if result & 2 else 0) - (result & 1)
            table[n][u] = str(result), dest
    assert all(dest in table for row in table.values() for _, dest in row.values())
    return table


def reachable(table):
    seen = {0}
    queue = deque([0])
    while queue:
        for _, y in table[queue.popleft()].values():
            if y not in seen:
                seen.add(y)
                queue.append(y)
    return sorted(seen)


def execute(table, word, start=0):
    answers = []
    n = start
    for u in word:
        output, n = table[n][u]
        answers.append(output)
    return n, "".join(answers)


def separate(a, b):
    """Joint BFS from the empty states. Equal next events are not guessed."""
    todo = deque([(0, 0, "")])
    seen = {(0, 0)}
    while todo:
        x, y, prefix = todo.popleft()
        for u in ALPHABET:
            va, i = a[x][u]
            vb, j = b[y][u]
            if va != vb:
                return prefix + u
            if (i, j) not in seen:
                seen.add((i, j))
                todo.append((i, j, prefix + u))
    return ""


def partitions(tables):
    # Repeatedly split existing blocks, assigning the smallest member as
    # representative. This only checks the archived refinement and class tables.
    check = Check("refinement")
    blocks = [[(c, n) for c in LABELS for n in tables[c]]]
    for h in range(100):
        label = {s: group[0] for group in blocks for s in group}
        cold = Counter(label[c, 0] for c in LABELS)
        check.row(h, len(blocks), len(cold), sum(n * (n - 1) // 2 for n in cold.values()))
        pieces = []
        for group in blocks:
            by = defaultdict(list)
            for c, n in group:
                signature = tuple((y, label[c, after]) for y, after in tables[c][n].values())
                by[signature].append((c, n))
            pieces.extend(by.values())
        if len(pieces) == len(blocks):
            check.end(20)
            return label
        blocks = pieces
    raise ValueError("refinement did not stabilize")


def check_tables(tables, live, label):
    ports, classes = Check("ports"), Check("classes")
    mapping = {}
    compiled = {}
    tags = {}
    for c in LABELS:
        for x in live[c]:
            name = tags.setdefault(label[c, x], f"S{len(tags):04d}")
            ports.row(c, codes(x), name)
            mapping[c, x] = name
    for c in LABELS:
        for x in live[c]:
            arcs = tables[c][x]
            for symbol, dest in arcs.values():
                assert arcs[symbol] == (symbol, dest)
            data = tuple(elem for u in ALPHABET for elem in (arcs[u][0], mapping[c, arcs[u][1]]))
            assert compiled.setdefault(mapping[c, x], data) == data
    for name in sorted(compiled):
        classes.row(name, *compiled[name])
    ports.end(3683)
    classes.end(1245)
    return mapping


def check_cold(tables, live, label):
    cases = Check("cycles")
    layouts = Check("layouts")
    pairs = Check("cold_pairs")
    scores = Check("cold_scores")
    group_names = [dict() for _ in range(3)]
    classes = {}
    traces = {}
    empty = {}
    for i, c in enumerate(LABELS):
        version = f"V{(37 * i + 7) % 81:02d}"
        total = sum(map(int, c))
        series = []
        for period in CYCLES:
            word = execute(tables[c], period * 8)[1]
            series.append(word)
            cases.row(version, total, period, word)
        counts = tuple((w.count("2") + w.count("3"), w.count("1") + w.count("3")) for w in series)
        signatures = (total, (total, counts), (total, tuple(series)))
        traces[c] = signatures
        for index, signature in zip(group_names, signatures):
            index[signature] = min(index.get(signature, version), version)
        empty[c] = classes.setdefault(label[c, 0], c)
    for i, c in enumerate(LABELS):
        groups = [key[sig] for key, sig in zip(group_names, traces[c])]
        layouts.row(c, f"V{(37 * i + 7) % 81:02d}", sum(map(int, c)), len(tables[c]),
                    len(live[c]), *groups, empty[c])
    proper, deceptive = [], []
    tally = [Counter() for _ in range(3)]
    for c, d in combinations(LABELS, 2):
        word = separate(tables[c], tables[d])
        exact = int(not word)
        assert exact == (empty[c] == empty[d])
        guess = [int(x == y) for x, y in zip(traces[c], traces[d])]
        for j in range(3):
            tally[j][guess[j], exact] += 1
        if not word:
            proper.append((c, d))
        elif guess[-1]:
            deceptive.append((c, d))
        a, b = (execute(tables[key], word)[1] for key in (c, d))
        pairs.row(c, d, *guess, exact, len(word), word or "-", a or "-", b or "-")
    for j, key in enumerate(("capacity", "totals", "trace")):
        k = tally[j]
        scores.row(key, len(group_names[j]), k[1, 1], k[1, 0], k[0, 1], k[0, 0])
    cases.end(20736)
    layouts.end(81)
    pairs.end(3240)
    scores.end(3)
    assert len(proper) == 67 and len(deceptive) == 13
    return proper, deceptive


def periodic_checks(tables, deceptive):
    data = Check("repeated")
    for c, d in deceptive:
        for s in CYCLES:
            # A prefix of length 32 followed by the next four events suffices
            # here only because we explicitly certify recurrence in both lines.
            visits = []
            i = j = 0
            for t in range(37):
                visits.append((i, j))
                a, i = tables[c][i][s[t % 4]]
                b, j = tables[d][j][s[t % 4]]
                assert a == b
            begin = next(k for k in range(33) if visits[k] == visits[k + 4])
            assert len({(q, t % 4) for t, q in enumerate(visits[:begin + 4])}) == begin + 4
            data.row(c, d, s, -1, begin, 4)
    data.end(3328)

Q = {n: sum(map(int, codes(n))) for n in range(256)}


def backwards(a, b, left, right):
    """Shortest distinguishing continuations by reverse search on paired states."""
    vertices = [(i, j) for i in left for j in right if Q[i] == Q[j]]
    precedes = defaultdict(list)
    distance = {}
    for i, j in vertices:
        for u in ALPHABET:
            x, r = a[i][u]
            y, s = b[j][u]
            if x == y:
                precedes[r, s].append(((i, j), u))
            else:
                distance[i, j] = 1
    wave = deque(distance)
    while wave:
        z = wave.popleft()
        for before, _ in precedes[z]:
            if before not in distance:
                distance[before] = distance[z] + 1
                wave.append(before)
    witness = {}
    for i, j in sorted(distance, key=distance.get):
        for u in ALPHABET:
            x, r = a[i][u]
            y, s = b[j][u]
            if x != y:
                witness[i, j] = u
                break
            if distance.get((r, s)) == distance[i, j] - 1:
                witness[i, j] = u + witness[r, s]
                break
        assert len(witness[i, j]) == distance[i, j]
    return vertices, witness


def tag(c, d):
    return "has1" if "1" in c + d else "min2"


def idle_tests(tables, live, good, mapping):
    data = Check("warm_pairs")
    hist = Check("warm_counts")
    frozen = Check("quiet")
    erased = Check("reset")
    aggregate = defaultdict(Counter)
    products = {}
    for c, d in sorted(good + [(s, s) for s in LABELS]):
        a, b = tables[c], tables[d]
        scope = "across" if c != d else "within"
        all_pairs, wrong = backwards(a, b, live[c], live[d])
        if c != d:
            products[c, d] = wrong
        counts = Counter()
        for i, j in all_pairs:
            assert ((i, j) not in wrong) == (mapping[c, i] == mapping[d, j])
            if not 0 < Q[i] < sum(map(int, c)) or (c == d and i >= j):
                continue
            word = wrong.get((i, j), "")
            x, y = execute(a, word, i)[1], execute(b, word, j)[1]
            r, s = i, j
            valid = []
            for tick in range(37):
                valid.append((r, s) not in wrong)
                r, s = a[r]["0"][1], b[s]["0"][1]
            assert valid == sorted(valid) and valid[-1]
            n = valid.index(True)
            counts[n] += 1
            data.row(c, d, Q[i], codes(i), codes(j), n, len(word), word or "-", x or "-", y or "-")
        hist.row(c, d, scope, tag(c, d), counts.total(), counts[0],
                 sum(v for t, v in counts.items() if t <= 3), counts.total(), 0, max(counts))
        for labels in (tag(c, d), "all"):
            aggregate[scope, labels].update(counts)
        if c != d:
            for origin, alt in [(c, d), (d, c)]:
                reset = Counter()
                assert execute(tables[alt], "1" * 36)[1] == "0" * 36
                for load in live[origin]:
                    if not load:
                        continue
                    after, out = execute(tables[origin], "1" * 36, load)
                    assert after == 0 and out.count("1") == Q[load]
                    reset[1 + out.index("1")] += 1
                assert max(reset) <= 4
                erased.row(origin, alt, reset.total(), reset.total(), *(reset[t] for t in range(1, 5)))
    for key, bucket in sorted(aggregate.items()):
        for t in range(37):
            bad = sum(cnt for k, cnt in bucket.items() if k > t)
            n = bucket.total()
            frozen.row(*key, t, n, n - bad, bad, bucket[0], n - bucket[0])
    data.end(31539)
    hist.end(148)
    frozen.end(222)
    erased.end(134)
    return products


def last_three(tables, live):
    # Enumerate all three-symbol continuations of every physically reachable
    # state. A shorter prefix can be left padded by idling at the empty state.
    data = Check("formula")
    augmented = {}
    for c, table in tables.items():
        states = sorted({execute(table, "".join(u), i) for i in live[c]
                         for u in product(ALPHABET, repeat=3)})
        augmented[c] = states
        total = sum(map(int, c))
        reasons = Counter()
        first = None
        for n, h in states:
            recent_in = h.count("2") + h.count("3")
            recent_out = h.count("1") + h.count("3")
            can_accept = Q[n] + recent_out < total
            can_give = Q[n] - recent_in > 0
            for symbol in ALPHABET:
                y = table[n][symbol][0]
                result = int(symbol) & (int(can_accept) * 2 + int(can_give))
                if result != int(y):
                    reasons[int(y) ^ result] += 1
                    if first is None:
                        first = codes(n), h, symbol, y, result
        data.row(c, len(states), 4 * len(states), reasons.total(), reasons[2], reasons[1],
                 reasons[3], *(first or ("-",) * 5))
        assert (not reasons) == ("1" not in c)
    data.end(81)
    return augmented

def keyed(group, capacity, mode):
    bags = defaultdict(dict)
    for x, trace in group:
        if Q[x] in (0, capacity):
            continue
        if mode == "stock":
            sig = ""
        elif mode == "sum3":
            sig = trace.count("3") + trace.count("2"), trace.count("3") + trace.count("1")
        else:
            sig = trace[-int(mode[-1]):]
        bags[Q[x], sig].setdefault(x, []).append(trace)
    return bags


def suffix_checks(tables, expanded, mapping, paired):
    data = Check("suffix")
    examples = Check("suffix_witness")
    first = {}
    modes = ("stock", "last1", "last2", "last3", "sum3")
    for (c, d), wrong in paired.items():
        for mode in modes:
            left, right = [keyed(expanded[k], sum(map(int, k)), mode) for k in (c, d)]
            cases = matches = 0
            failures = set()
            for key in left.keys() & right.keys():
                a, b = left[key], right[key]
                count_a, count_b = Counter(), Counter()
                for x, histories in a.items():
                    count_a[mapping[c, x]] += len(histories)
                for y, histories in b.items():
                    count_b[mapping[d, y]] += len(histories)
                cases += count_a.total() * count_b.total()
                matches += sum(n * count_b[group] for group, n in count_a.items())
                for i in a:
                    for j in b:
                        if (i, j) in wrong:
                            failures.add((i, j))
                            pair = tag(c, d), mode
                            example = c, d, i, j, min(a[i]), min(b[j])
                            first[pair] = min(example, first.get(pair, example))
            data.row(c, d, tag(c, d), mode, cases, matches, cases - matches, len(failures))
    for key, (c, d, i, j, x, y) in sorted(first.items()):
        word = paired[c, d][i, j]
        u = execute(tables[c], word, i)[1]
        v = execute(tables[d], word, j)[1]
        examples.row(*key, c, d, codes(i), codes(j), x, y, word, u, v)
    data.end(335)
    examples.end(9)


def length_checks(tables, paired):
    # Check arbitrarily long matching tails by the predecessor relation.
    # Allow different requests in the two worlds. Match only actual outcomes.
    limits = load("memory_limit")
    assert len(limits) == len(paired)
    distribution = Counter()
    for row, ((c, d), wrong) in zip(limits, paired.items(), strict=True):
        assert (row["left"], row["right"], row["type"]) == (c, d, tag(c, d))
        incoming = defaultdict(set)
        for i, j in wrong:
            for x, a in tables[c][i].values():
                for y, b in tables[d][j].values():
                    if x == y and (a, b) in wrong:
                        incoming[a, b].add((i, j))
        # Repeatedly peel vertices with no remaining predecessor.
        remaining = set(wrong)
        count = []
        while remaining:
            count.append(len(remaining))
            peel = {state for state in remaining if not incoming[state] & remaining}
            if not peel:
                break
            remaining -= peel
        necessary = -1 if remaining else len(count)
        distribution[necessary] += 1
        count.extend([len(remaining)] * 6)
        assert [int(row["bad" + str(h)]) for h in range(6)] == count[:6]
        assert int(row["necessary"]) == necessary
        start = int(row["start_a"], 4), int(row["start_b"], 4)
        word = row["common"]
        assert start in wrong and word
        i, outputs = execute(tables[c], word, start[0])
        j, other = execute(tables[d], word, start[1])
        assert outputs == other == word
        assert (codes(i), codes(j)) == (row["end_a"], row["end_b"])
        assert row["separator"] == wrong[i, j]
        if remaining:
            assert (i, j) == start and start in remaining
        else:
            assert len(word) + 1 == necessary
    assert distribution == {3: 56, 5: 2, -1: 9}
    return distribution


def reported_examples(tables, mapping):
    for c, prefix, x, kind in (("2113", "202020", "0102", "S0429"),
                                ("2122", "002022", "1101", "S0441")):
        n, received = execute(tables[c], prefix)
        assert received == prefix and codes(n) == x
        assert mapping[c, 0] == "S0426" and mapping[c, n] == kind
        assert execute(tables[c], "30", n) == (n, "30")
        assert execute(tables[c], "11", n)[1] == ("11" if c == "2113" else "10")
    for c, prefix, seq in (("2213", "202020200", ["0013"] * 7),
                           ("3113", "22223", "3010 2101 2011 1102 1012 0103 0013".split())):
        assert [codes(execute(tables[c], prefix + "0" * n)[0]) for n in range(7)] == seq
    for c, seq in (("1113", "1012 0102 0011 0001"), ("1212", "1012 0111 0101 0010")):
        assert [codes(execute(tables[c], "2020202" + "1" * n)[0]) for n in range(4)] == seq.split()


def check():
    tables = {c: build(c) for c in LABELS}
    live = {c: reachable(tables[c]) for c in LABELS}
    label = partitions(tables)
    mapping = check_tables(tables, live, label)
    good, bad = check_cold(tables, live, label)
    periodic_checks(tables, bad)
    print("Joint searches and periodic traces passed", len(good), len(bad), flush=True)
    paired = idle_tests(tables, live, good, mapping)
    expanded = last_three(tables, live)
    suffix_checks(tables, expanded, mapping, paired)
    limits = length_checks(tables, paired)
    reported_examples(tables, mapping)
    print("Warm states, transitions and suffix bounds passed", dict(limits), flush=True)


if __name__ == "__main__":
    check()
