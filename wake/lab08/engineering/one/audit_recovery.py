"""Check independence of unobserved bits and count observer equivalence classes."""

from collections import Counter
from itertools import combinations, product

from audit_withdrawal import feasible, rows

STATES = range(512)
BITS = tuple(1 << i for i in range(9))


def initials(truth):
    order = [sum(group) for k in range(5) for group in combinations(BITS, k)]
    capped = [w for w in order if w.bit_count() <= 3]
    # Group new states by what is visible to a fixed observer.
    hist = {w: Counter((n & w, truth[n]) for n in STATES) for w in capped}
    options = {}
    expected = {}
    costs = Counter()
    for m in STATES:
        val = truth[m]
        # For an increasing predicate, agreement of both extreme completions
        # proves that every completion of the visible coordinates agrees.
        stable = next(w for w in order if truth[m & w] == truth[m | (511-w)])
        critical = sum(b for b in BITS if truth[m ^ b] != val)
        best = min(capped, key=lambda w: hist[w][m & w, not val])
        loss = hist[best][m & best, not val]
        present = stable if val else m
        options[m] = {"all": 511, "present": present, "pivotal": critical,
                      "dual": stable, "best_three": best}
        expected[m] = (int(val), present, critical, stable, best, loss)
        costs[val, stable.bit_count(), loss] += 1
    for row in rows("supports.csv"):
        assert tuple(map(int, list(row.values())[1:])) == expected.pop(int(row["start"]))
    assert not expected and costs == {(True, 3, 0): 247, (False, 3, 0): 247, (False, 4, 8): 18}
    return options


def batches(truth, options):
    counts = Counter()
    samples = {}
    for m, n in product(STATES, repeat=2):
        size = (n ^ m).bit_count()
        for tag, w in options[m].items():
            counts[tag, size, 0] += 1
            if m & w != n & w:
                counts[tag, size, 1] += 1
            elif truth[m] != truth[n]:
                counts[tag, size, 2 if truth[m] else 3] += 1
                key = tag, int(truth[m])
                samples[key] = min(samples.get(key, (10,)), (size, m, n, w))
    groups = {(p, k) for p in options[0] for k in range(10)}
    for row in rows("batches.csv"):
        key = row["policy"], int(row["edits"])
        groups.remove(key)
        assert tuple(map(int, list(row.values())[2:])) == tuple(counts[(*key, j)] for j in range(4))
    assert not groups
    for row in rows("batches_examples.csv"):
        assert samples.pop((row["policy"], int(row["wrong_answer"]))) == tuple(
            map(int, list(row.values())[2:]))
    assert not samples


def successive(truth, options):
    results = {}
    cases = {}
    for tag in ("renew", "on_flip", "pivotal_hit", "pivotal_always"):
        initial = "pivotal" if tag.startswith("pivotal") else "dual"
        counts = [0] * 7
        for m, a, b in product(STATES, BITS, BITS):
            mid, end = m ^ a, m ^ a ^ b
            w = options[m][initial]
            first = bool(w & a)
            if truth[m] != truth[mid]:
                assert first
            adopt = {"renew": first, "on_flip": truth[m] != truth[mid],
                     "pivotal_hit": first, "pivotal_always": True}[tag]
            current = options[mid][initial] if adopt else w
            second = bool(current & b)
            counts[0] += 1
            counts[2] += first
            counts[3] += adopt
            counts[4] += second
            if not second and truth[mid] != truth[end]:
                counts[5 if truth[mid] else 6] += 1
                ai, bi = BITS.index(a), BITS.index(b)
                key = tag, int(truth[mid])
                cases.setdefault(key, (m, f"r{ai//3}{ai%3}", f"r{bi//3}{bi%3}",
                                       w, int(first), int(adopt), mid, current, 0, end))
        results[tag] = counts
    for row in rows("twice.csv"):
        assert results.pop(row["policy"]) == list(map(int, list(row.values())[1:]))
    assert not results
    for row in rows("twice_examples.csv"):
        sample = cases.pop((row["policy"], int(row["wrong_answer"])))
        assert tuple(map(str, sample)) == tuple(list(row.values())[2:])
    assert not cases


def check():
    truth = [feasible(m) for m in STATES]
    options = initials(truth)
    batches(truth, options)
    successive(truth, options)
    print("All observation bounds, batches and consecutive edits verified independently.")
