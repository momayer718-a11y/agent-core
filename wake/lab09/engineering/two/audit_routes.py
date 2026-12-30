"""Independent check using Prüfer words, explicit cuts and exhaustive read sets.

This module never imports the site generator, learner, receiver or scorer.
"""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from itertools import combinations, permutations, product
from pathlib import Path
import json

NAMES = ("current", "zero", "cuts", "singles", "joint", "oracle")


def read(name):
    with Path(name).open(encoding="utf-8", newline="") as stream:
        yield from DictReader(stream)


def parse(word):
    return tuple(map(int, word.split(".")))


def setup(n):
    if n == 4:
        return ("01", "12", "23"), ("30", "02", "31")
    if n == 5:
        return ("24", "13", "02", "12"), ("40", "32", "14", "30", "01", "43")
    raise ValueError("bad size")


def loss_sets(n):
    if n == 4:
        return {r: "missing_"+str(r.bit_count()) for r in range(512)}
    out = {0: "intact"}
    for slots in combinations(range(16), 4):
        r = {k//4 for k in slots}
        c = {k % 4 for k in slots}
        mask = sum(1 << k for k in slots)
        if len(r) == 1:
            out[mask] = "one_job"
        if len(c) == 1:
            out[mask] = "one_source"
        if len(r) == len(c) == 4:
            out[mask] = "scattered"
    assert len(out) == 33
    return out


def ordinary_trees(n):
    """Decode the word by removing the smallest available leaf at each step."""
    for word in product(range(n), repeat=n-2):
        left = set(range(n))
        result = []
        for j, parent in enumerate(word):
            leaf = min(left.difference(word[j:]))
            left.remove(leaf)
            result.append(tuple(sorted((leaf, parent))))
        result.append(tuple(sorted(left)))
        yield result


def bit_pattern(side, pairs):
    return sum(1 << k for k, pair in enumerate(pairs)
               if (int(pair[0]) in side) != (int(pair[1]) in side))


def truths(n):
    history, questions = setup(n)
    s = n-1
    dataset = {}
    for tree in ordinary_trees(n):
        columns = {}
        for missing_edge in tree:
            group = {0}
            while True:
                new = set(group)
                for edge in tree:
                    if edge != missing_edge and group.intersection(edge):
                        new.update(edge)
                if new == group:
                    break
                group = new
            columns[missing_edge] = bit_pattern(group, history+questions)
        for perm in permutations(tree):
            outputs = [sum(1 << j for j, edge in enumerate(perm) if columns[edge] >> t & 1)
                       for t in range(s+len(questions))]
            raw = sum(value << (s*j) for j, value in enumerate(outputs[:s]))
            dataset[perm] = raw, tuple(outputs[s:])
    assert len(dataset) == len({r for r, _ in dataset.values()}) == {4: 96, 5: 3000}[n]
    return dataset


@lru_cache(maxsize=None)
def cut_column(n, missing, visible):
    # Allow either side of each historical edge even for an all-constant cut.
    old, new = setup(n)
    possibilities = []
    guess = None
    for sides in product((False, True), repeat=n-1):
        side = {i+1 for i, flag in enumerate(sides) if flag}
        observed = bit_pattern(side, old)
        if observed & ~missing == visible:
            possibilities.append(bit_pattern(side, new))
        if observed == visible:
            guess = bit_pattern(side, new)
    assert guess is not None
    return guess, min_max(possibilities)


def min_max(masks):
    common = combined = masks[0]
    for value in masks[1:]:
        common &= value
        combined |= value
    return common, combined


def column(s, matrix, j):
    return sum(((matrix >> (i*s+j)) & 1) << i for i in range(s))


@lru_cache(maxsize=None)
def choices(s, family):
    """Return the cheapest robust plan for each possible set of live sources."""
    def key(mask):
        items = [i for i in range(s) if (1 << i) & mask]
        return len(items), items
    good = [r for r in range(1, 1 << s) if all(r & p for p in family)]
    return tuple(min((r for r in good if r | live == live), key=key, default=0)
                 for live in range(1 << s))


@lru_cache(maxsize=None)
def projected(s, common, combined):
    options = tuple(p for p in range(1, 1 << s)
                    if common & p == common and combined | p == combined)
    assert options
    return choices(s, options)


@lru_cache(maxsize=None)
def decision(s, guess, low, high, paths):
    inf, sup = min_max(paths)
    minimal = tuple(p for p in paths if all(p == q or (q | p) != p for q in paths))
    # Compare to the full, uncompressed collection of predicted routes.
    exact = choices(s, paths)
    assert exact == choices(s, minimal)
    live = range(1 << s)
    guesses = tuple(min((1 << j for j in range(s) if k & guess & (1 << j)), default=0)
                    for k in live)
    plans = (projected(s, 0, (1 << s)-1), guesses, projected(s, low, high),
             projected(s, inf, sup), exact)
    return (guess, low, high, inf, sup, minimal), plans


def rule_table(n):
    result = {}
    for row in read(f"rules{n}.csv"):
        i = int(row["id"])
        assert i == len(result)
        params = tuple(int(row[k]) for k in ("guess", "cut_low", "cut_high", "must", "may"))
        result[i] = ((*params, parse(row["minimal"])),
                     tuple(tuple(int(c, 16) for c in row[k]) for k in NAMES[:-1]))
    assert len(set(result.values())) == len(result)
    return result


def read_books(n):
    books = defaultdict(dict)
    for suffix in ([""] if n == 4 else ["a", "b"]):
        for row in read(f"books{n}{suffix}.csv"):
            m, v = int(row["missing"]), int(row["visible"])
            assert v not in books[m]
            books[m][v] = int(row["possibilities"]), parse(row["rules"])
    return books


def readings(n):
    s = n-1
    jobs, questions = setup(n)
    unseen = sorted(set("".join(sorted(pair)) for pair in questions))
    where = [unseen.index("".join(sorted(pair))) for pair in questions]
    data = truths(n)
    losses = loss_sets(n)
    rules = rule_table(n)
    books = read_books(n)
    assert set(books) == set(losses)
    freq = Counter()
    used = set()
    for m, kind in losses.items():
        groups = defaultdict(list)
        for raw, future in data.values():
            groups[raw & ~m].append(future)
        assert set(groups) == set(books[m])
        for v, cases in groups.items():
            count, book = books[m][v]
            assert count == len(cases) and len(book) == len(questions)
            used.update(book)
            cuts = [cut_column(n, column(s, m, i), column(s, v, i)) for i in range(s)]
            for j, col in enumerate(where):
                a = b = c = 0
                for k, (g, (lo, hi)) in enumerate(cuts):
                    a |= ((g >> j) & 1) << k
                    b |= ((lo >> j) & 1) << k
                    c |= ((hi >> j) & 1) << k
                actual = [case[j] for case in cases]
                predicted = decision(s, a, b, c, tuple(sorted(set(actual))))
                tid = book[col]
                assert predicted == rules[tid], (n, m, v, j, tid, predicted, rules[tid])
                for path in actual:
                    freq[kind, tid, path] += 1
    assert used == set(rules)
    return freq, rules, books, data


def audit_scores(n, freq, rules):
    s = n-1
    full = (1 << s)-1
    margins = defaultdict(Counter)
    totals = defaultdict(Counter)
    for (pattern, tid, path), weight in freq.items():
        changed = sum(1 << ((j+1) % s) for j in range(s) if path >> j & 1)
        for live in range(1 << s):
            if live.bit_count() < s-1:
                continue
            available = "all" if live == full else "one_down"
            outputs = [values[live] for values in rules[tid][1]]
            joint = outputs[-1]
            pair = margins[pattern, available]
            pair["cases"] += weight
            if not joint:
                pair["unresolved_live" if live & path else "unresolved_no_copy"] += weight
            for index in (2, 3):
                baseline = outputs[index]
                if baseline and (not joint or joint.bit_count() > baseline.bit_count()):
                    raise AssertionError(("unexpected decline", n, pattern, tid))
                if joint and not baseline:
                    pair["new_vs_"+NAMES[index]] += weight
                if joint and baseline and joint.bit_count() < baseline.bit_count():
                    pair["fewer_vs_"+NAMES[index]] += weight
            for condition, target in (("stable", path), ("shift", changed)):
                oracle = min((1 << k for k in range(s) if target & live & (1 << k)), default=0)
                for i, chosen in enumerate(outputs+[oracle]):
                    assert chosen | live == live
                    group = totals[pattern, available, condition, NAMES[i]]
                    cost = chosen.bit_count()
                    group["cases"] += weight
                    group["reads"] += cost*weight
                    group["largest"] = max(group["largest"], cost)
                    if not chosen:
                        group["unresolved"] += weight
                    elif chosen & target:
                        group["correct"] += weight
                        group["correct_reads"] += weight*cost
                    else:
                        assert i == 1 or condition == "shift"
                        group["wrong"] += weight
    for row in read(f"scores{n}.csv"):
        key = tuple(row.pop(k) for k in ("loss", "live", "world", "method"))
        assert key in totals and totals.pop(key) == Counter({k: int(v) for k, v in row.items()}), key
    for row in read(f"pairs{n}.csv"):
        key = row.pop("loss"), row.pop("live")
        assert key in margins and margins.pop(key) == Counter({k: int(v) for k, v in row.items()}), key
    assert not totals and not margins
    return sum(freq.values())*n


def audit_examples(n, data, rules, books):
    questions = setup(n)[1]
    order = sorted("".join(sorted(q)) for q in questions)
    cases = json.loads(Path(f"cases{n}.json").read_text(encoding="utf-8"))
    for name, ex in cases.items():
        pair = "".join(map(str, ex["request"]))
        j = questions.index(pair)
        column_number = order.index("".join(sorted(pair)))
        if name in ("different_feasibility", "different_cost"):
            for item in (ex["first"], ex["second"]):
                idx = books[item["missing"]][item["visible"]][1][column_number]
                desc, results = rules[idx]
                assert item["token"] == idx and tuple(item["minimal"]) == desc[-1]
                assert desc[3:5] == (ex["must"], ex["may"])
                assert results[-1][ex["live"]] == item["joint"]
            a, b = (ex[key]["joint"] for key in ("first", "second"))
            assert (bool(a) != bool(b) if name == "different_feasibility"
                    else a and b and a.bit_count() != b.bit_count())
            continue

        def site(key):
            wiring = tuple(map(tuple, ex[key]))
            old, real = data[wiring]
            assert old & ~ex["missing"] == ex["visible"]
            return real[j]
        if name == "disjoint":
            assert site("wiring_a") == ex["path_a"]
            assert site("wiring_b") == ex["path_b"]
            assert not ex["path_a"] & ex["path_b"]
            continue
        target = site("wiring_by_source")
        assert target == ex["path"]
        assert ex["shifted_path"] == (target*2) % ((1 << (n-1))-1) or (
            target == ex["shifted_path"] == (1 << (n-1))-1)
        tid = books[ex["missing"]][ex["visible"]][1][column_number]
        live = ex["live"]
        got = ex["decisions"]
        assert [got[k] for k in NAMES[:-1]] == [v[live] for v in rules[tid][1]]
        assert got["oracle"] == (target & live) & -(target & live)
        assert {"joint_after_shift_wrong": got["joint"] and not got["joint"] & ex["shifted_path"],
                "zero_wrong": got["zero"] and not got["zero"] & target,
                "unknown_despite_live_copy": not got["joint"] and target & live,
                "joint_only": got["joint"] and not got["singles"],
                "joint_cheaper": got["joint"] and
                got["joint"].bit_count() < got["singles"].bit_count()}[name]


def run(n):
    freq, rules, books, data = readings(n)
    checks = audit_scores(n, freq, rules)
    audit_examples(n, data, rules, books)
    assert checks == {4: 589824, 5: 2970000}[n]
    return len(data), sum(map(len, books.values())), len(rules), checks


if __name__ == "__main__":
    import sys
    print(run(int(sys.argv[1])))
