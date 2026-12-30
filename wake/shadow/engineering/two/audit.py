"""Independent oracle: delete actual slots, then enumerate assignments of every ID.

This file imports no implementation from the experiment. Tables are evidence to
check, never labels for the oracle. A mask uses bits 2*j and 2*j+1 for mark j.
"""

from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path
import csv
import json

BASE = Path(__file__).resolve().parent
ROUTES = tuple("".join(p) for p in permutations("0123"))
IDENTITY = "0123"
METHODS = ("none", "last", "both", "known")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def read_csv(name):
    with (BASE / name).open() as f:
        return list(csv.DictReader(f))


def count_word(word):
    return "".join(str(word.count(c)) for c in IDENTITY)


def histories(rules):
    # Produce observed data first, then invert the generator by exact matches.
    first, pairs = defaultdict(set), defaultdict(set)
    for p in ROUTES:
        cases = set()
        for a, b in combinations(IDENTITY, 2):
            slots = IDENTITY + a + b
            for k in range(6):
                live = slots[:k] + slots[k+1:]
                receipt = "".join(p[int(x)] for x in live)
                cases.add((count_word(slots), count_word(receipt)))
        require(len(cases) == 24, "loss weighting")
        for u in cases:
            first[u].add(p)
            for v in cases:
                pairs[u + v].add(p)
    require(len(first) == 96 and len(pairs) == 6024, "training coverage")
    sizes = Counter()
    weight = {method: Counter() for method in METHODS}
    for row in read_csv("histories.csv"):
        key = tuple(row[k] for k in ("c1", "d1", "c2", "d2"))
        possible = tuple(sorted(pairs.pop(key)))
        last = tuple(sorted(first[key[2:]]))
        require(rules[int(row["both"])] == possible and rules[int(row["last"])] == last
                and int(row["worlds"]) == len(possible), ("learned rule", key))
        for p in possible:
            for method, rule in zip(METHODS, (ROUTES, last, possible, (p,)), strict=True):
                weight[method][rule, p] += 1
                sizes[method, len(rule)] += 1
    require(not pairs, "omitted observation")
    for r in read_csv("fit.csv"):
        require(sizes.pop((r["method"], int(r["candidates"]))) == int(r["worlds"]), r)
    require(not sizes and all(w.total() == 13824 for w in weight.values()), "fit totals")
    return weight


def forms():
    # Independently order the ownership patterns by a base-three integer.
    for shared in (0, 1):
        for value in range(81):
            word = "".join("UV*"[(value // 3**i) % 3] for i in range(3, -1, -1))
            if word.count("*") == shared and len(set(word)) > 1:
                yield word


def outcomes(word, p):
    slots = [(p[i], t) for i, owner in enumerate(word)
             for t in ("UV" if owner == "*" else owner)]
    for bits in range(1 << len(slots)):
        u = v = 0
        counts = [0, 0, 0, 0]
        for i, (mark, t) in enumerate(slots):
            if bits & (1 << i):
                j = int(mark)
                name = 1 << (2*j + counts[j])
                if t == "U":
                    u |= name
                else:
                    v |= name
                counts[j] += 1
        yield tuple(counts), u, v


def allocations(word):
    pools = {}
    for p in ROUTES:
        possible = defaultdict(set)
        for d, u, v in outcomes(word, p):
            possible[d].add((u, v))
            if 2 in d:
                # Swap only the two names in the common lane.
                toggle = 3 << (2 * d.index(2))
                possible[d].add((u ^ toggle, v ^ toggle))
        pools[p] = possible
    return pools


def symbol(masks):
    if not masks:
        return "x"
    sizes = {min(2, m.bit_count()) for m in masks}
    if len(sizes) > 1:
        return "?"
    if sizes == {1}:
        if len(masks) > 1:
            return "o"
        return str((next(iter(masks)).bit_length() - 1) // 2)
    return "z" if sizes == {0} else "m"


def answers_and_sets(rules):
    lines = (BASE / "forecasts.txt").read_text().splitlines()
    require(len(lines) == len(rules) == 335 and all(len(r) == 3520 for r in lines),
            "forecast dimensions")
    full = defaultdict(list)
    offsets = {}
    pos = 0
    for word in forms():
        pools = allocations(word)
        observations = sorted(set().union(*(set(t) for t in pools.values())))
        for i, d in enumerate(observations):
            offsets[word, d] = pos + 2*i
        for k, model in enumerate(rules):
            each = defaultdict(set)
            for p in model:
                for d, pairs in pools[p].items():
                    each[d].update(pairs)
            stable = True
            for d in observations:
                pairs = each[d]
                u = {pair[0] for pair in pairs}
                v = {pair[1] for pair in pairs}
                code = symbol(u) + symbol(v)
                start = offsets[word, d]
                require(lines[k][start:start+2] == code, ("forecast", word, k, d))
                stable &= len(u) == 1
            if "*" not in word and stable:
                full[k].append("".join(str(i) for i, t in enumerate(word) if t == "U"))
        pos += 2*len(observations)
    require(pos == 3520, "catalog coverage")
    return lines, offsets, full


def groups(rules, full, counts):
    totals = Counter()
    for (rule, _), n in counts["both"].items():
        totals[rule] += n
    parts = read_csv("partitions.csv")
    require(len(parts) == len(rules), "missing partition")
    for i, r in enumerate(parts):
        # Two lanes are in one block iff no fully recoverable subset separates them.
        groups = defaultdict(str)
        for lane in IDENTITY:
            groups[tuple(lane in s for s in full[i])] += lane
        blocks = "|".join(sorted(groups.values()))
        require(list(r.values()) == [str(i), str(len(rules[i])), str(totals[rules[i]]),
                                      blocks, str(len(full[i])), "|".join(sorted(full[i]))], r)


def relabel(rule, actual):
    # Permuting all marks by the inverse true map makes the true map identity.
    # Both singleton IDs and predictions change names together. All six
    # transpositions remain in the test, in a potentially different order.
    translate = str.maketrans(actual, IDENTITY)
    return tuple(sorted(p.translate(translate) for p in rule))


def grade(book, offsets, word, route):
    for d, u, v in outcomes(word, route):
        at = offsets[word, d]
        for t, mask in enumerate((u, v)):
            ch = book[at+t]
            true = min(mask.bit_count(), 2)
            predicted = {"z": 0, "m": 2, "x": -2, "?": -1}.get(ch, 1)
            if predicted < 0:
                state = "undecided" if ch == "?" else "impossible"
            else:
                state = "right" if true == predicted else "wrong"
            assigned = ch.isdigit()
            if assigned:
                require(d[int(ch)] == 1, "named an indistinguishable ID")
            correct_id = assigned and mask == 1 << (2*int(ch))
            yield state, true == 1, correct_id, assigned and not correct_id, ch == "o", (
                predicted == 1 and true != 1), (predicted != 1 and true == 1)


def add(total, observation, n):
    total["judgments"] += n
    total[observation[0]] += n
    for k, b in zip(("actual_one", "named_right", "named_wrong", "one_unnamed",
                     "false_one", "missed_one"), observation[1:], strict=True):
        if b:
            total[k] += n


def check_scores(rules, lines, offsets, counts):
    books = dict(zip(rules, lines, strict=True))
    pairings = Counter()
    right_count_wrong_id = Counter()
    scores = defaultdict(Counter)
    exchanges = [p for p in ROUTES if sum(a != b for a, b in zip(IDENTITY, p)) == 2]
    for method, weights in counts.items():
        compressed = Counter()
        for (m, p), n in weights.items():
            compressed[relabel(m, p)] += n
        for model, n in compressed.items():
            for word in forms():
                case = "B" if "*" in word else "A"
                initial = list(grade(books[model], offsets, word, IDENTITY))
                for g in initial:
                    add(scores[case, method], g, n)
                if case == "A":
                    for p in exchanges:
                        key = (p,) if method == "known" else model
                        later = grade(books[key], offsets, word, p)
                        for a, b in zip(initial, later, strict=True):
                            add(scores["swap", method], b, n)
                            pairings[method, a[0], b[0]] += n
                            if b[0] == "right" and b[3]:
                                right_count_wrong_id[method] += n
    for r in read_csv("results.csv"):
        case, method = r.pop("case"), r.pop("method")
        actual = scores.pop((case, method))
        require(actual["judgments"] == {"A": 6193152, "B": 28311552, "swap": 37158912}[case],
                "denominator")
        require(all(int(v) == actual[k] for k, v in r.items()), (case, method, r))
    require(not scores, "missing result rows")
    for r in read_csv("reversals.csv"):
        require(pairings.pop((r["method"], r["before"], r["after"])) == int(r["judgments"]), r)
    require(not pairings, "missing transitions")
    require(right_count_wrong_id["both"] == 1097856, "correct count, wrong name")


def check_witnesses(rules, lines, offsets):
    examples = json.loads((BASE / "witnesses.json").read_text())
    # Both tickets have one success. Exchanging their marks changes both names only.
    pos = offsets["UVVV", (1, 1, 0, 0)]
    require(rules[0] == (IDENTITY,) and lines[0][pos:pos+2] == "01", "two-name witness")
    require(((1, 1, 0, 0), 4, 1) in outcomes("UVVV", "1023"), "hidden label swap")
    mixed = examples.pop("mis_scoped")
    require(mixed["verdict"] == {"state": "verified", "effects": ["new.0.0"]}, "scope control")
    require(sorted(examples) == ["one_shared", "silent_swap", "split_group", "stable_group",
                                 "two_shared"], "witnesses")
    for name, item in examples.items():
        a, b = item["history"]
        matches = [r for r in read_csv("histories.csv") if
                   [r["c1"], r["d1"], r["c2"], r["d2"]] == a+b]
        k, word = item["rule"], item["owners"]
        require(len(matches) == 1 and k == int(matches[0]["both"]), name)
        d = tuple(sum(m == j and r == "north" for _, m, r in item["receipts"]) for j in range(4))
        start = offsets[word, d]
        require(item["forecast"] == lines[k][start:start+2], name)
        options = allocations(word)
        for i, (p, owners) in enumerate(item["current_route_and_owners_by_id"]):
            require((p in rules[k]) == (name != "silent_swap" or i == 0), name)
            u = sum(1 << j for j, t in enumerate(owners) if t == "U")
            v = sum(1 << j for j, t in enumerate(owners) if t == "V")
            require((u, v) in options[p][d], name)


def check_compression(rules, lines, offsets, full, counts):
    # Derive the block approximation by matching all recoverable set images.
    # Score under normalized labels, reconstructing the cyclic prior by hand.
    books = dict(zip(rules, lines, strict=True))
    recoverable = dict(zip(rules, (full[i] for i in range(len(rules))), strict=True))
    cyclic = ("0123", "1230", "2301", "3012")
    recoverable[cyclic] = []
    row = ["x"] * 3520
    for word in forms():
        poss = allocations(word)
        for d in set().union(*(set(poss[p]) for p in cyclic)):
            pairs = set().union(*(poss[p].get(d, set()) for p in cyclic))
            i = offsets[word, d]
            row[i:i+2] = [symbol({pair[t] for pair in pairs}) for t in (0, 1)]
    books[cyclic] = "".join(row)
    at = offsets["UVUV", (1, 1, 0, 0)]
    require(books[cyclic][at:at+2] == "oo" and books[ROUTES][at:at+2] == "??",
            "cyclic witness")

    def image(p, s):
        return {p[int(i)] for i in s}

    def projections(model):
        edges = tuple(p for p in ROUTES
                      if all(any(p[i] == q[i] for q in model) for i in range(4)))
        blocks = tuple(p for p in ROUTES
                       if all(image(p, s) == image(model[0], s) for s in recoverable[model]))
        return {"raw": model, "edges": edges, "blocks": blocks}

    grouped = Counter()
    for (model, p), n in counts["both"].items():
        grouped[relabel(model, p)] += n
    grouped[cyclic] = 4
    actuals = defaultdict(Counter)
    for model, n in grouped.items():
        families = ["cyclic"] if model == cyclic else ["all"]
        if len(model) == 6:
            families.append("six_split" if recoverable[model] else "six_joined")
        for mode, projected in projections(model).items():
            for word in forms():
                case = "B" if "*" in word else "A"
                indices = (offsets[word, d] + t for d, _, _ in outcomes(word, IDENTITY)
                           for t in (0, 1))
                grading = grade(books[projected], offsets, word, IDENTITY)
                for index, result in zip(indices, grading, strict=True):
                    old, new = books[model][index], books[projected][index]
                    for family in families:
                        dest = actuals[family, case, mode]
                        add(dest, result, n)
                        if old != new:
                            dest["changed"] += n
                            if old not in "x?" and new in "x?":
                                dest["lost_count"] += n
                            if old.isdigit():
                                dest["lost_name"] += n
    require(len(actuals) == 24, "missing comparison")
    for r in read_csv("compression.csv"):
        key = (r.pop("family"), r.pop("case"), r.pop("handoff"))
        actual = actuals.pop(key)
        require(all(actual[k] == int(v) for k, v in r.items()), (key, actual))
    require(not actuals, "missing compression rows")


def audit():
    rules = [tuple(row) for row in json.loads((BASE / "rules.json").read_text())]
    require(rules == sorted(set(rules)) and all(m and tuple(sorted(set(m))) == m
                                              and set(m) <= set(ROUTES) for m in rules), "rules")
    counts = histories(rules)
    lines, offsets, full = answers_and_sets(rules)
    groups(rules, full, counts)
    check_scores(rules, lines, offsets, counts)
    check_witnesses(rules, lines, offsets)
    check_compression(rules, lines, offsets, full, counts)
    print("Independent check passed: omissions, both ID orders, 1179200 symbols, scores, changes, ablations.")


if __name__ == "__main__":
    audit()
