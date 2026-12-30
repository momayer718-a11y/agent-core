"""Independent counts from arrival positions, rank polynomials and small colorings.

No learner, simulation or renderer is imported. All comparisons use integers.
"""

from collections import Counter
from itertools import combinations, product
import json
from math import comb, factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
STABLE = ("current", "guess", "after", "parity", "pair", "full", "flip")
CHANGED = ("drift", "brake")


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def clocks(n):
    """Place two addition symbols on the whole event line. Reject negative stock."""
    for first, second in combinations(range(n + 4), 2):
        level = n
        for t in range(n + 4):
            level += 1 if t in (first, second) else -1
            if level < 0:
                break
        else:
            require(level == 0, "unserved")
            yield first, second


def opportunities(n, positions, additions, fifo):
    """Trace just the old count and the at most two named newcomers."""
    new = ""
    old = n
    for t in range(n + 4):
        if t in positions:
            new += additions[positions.index(t)]
            continue
        if old and (fifo or not new):
            yield old, new, "M"
            old -= 1
        else:
            yield old, new, new[0] if fifo else new[-1]
            new = new[1:] if fifo else new[:-1]
    require(not old and not new, "bad clock")


def score(right, wrong, total):
    return (right, wrong, total - right - wrong)


def minimum_distribution(trace):
    """Count lexicographic hits without simulating any of the n! old permutations.

    In suffixes with k old items the next rank has k possibilities, exactly
    one of which is minimal. These successive ranks form a bijection to
    permutations. L precedes every old name, and Z follows every old name.
    """
    poly = Counter({0: 1})
    for old, new, actual in trace:
        if actual == "M":
            choices, hits = old, int("L" not in new)
        else:
            choices = 1
            hits = int(actual == "L" or (not old and "L" not in new))
        changed = Counter()
        for degree, ways in poly.items():
            if choices > hits:
                changed[degree] += ways * (choices - hits)
            if hits:
                changed[degree + 1] += ways * hits
        poly = changed
    return {score(h, len(trace) - h, len(trace)): w for h, w in poly.items()}


def reversed_score(trace, trained_fifo, signs_agree, protected):
    # Opposite priorities take different items whenever a newcomer and a
    # competitor coexist. For an old-only pair their relative signs suffice.
    answering = True
    right = wrong = 0
    for old, new, _ in trace:
        if old + len(new) == 1:
            right += 1
        elif answering:
            if new:
                wrong += int(not (trained_fifo and old > 2))
                answering = not protected
            elif old == 2:
                right += int(signs_agree)
                wrong += int(not signs_agree)
                answering = signs_agree or not protected
    return score(right, wrong, len(trace))


def accumulate(n, tag):
    total, mass = n + 2, factorial(n)
    # Agreement of the last-pair bit and the first pair read backwards.
    # With three names, the middle name must be a local extremum.
    matches = 0 if n == 2 else 4 if n == 3 else mass // 2
    hist = {k: Counter() for k in STABLE + CHANGED}
    early = {k: Counter() for k in hist}
    times = list(clocks(n))
    fifo = tag == "A"
    for pos in times:
        for arrivals in ("LZ", "ZL"):
            base = list(opportunities(n, pos, arrivals, fifo))
            other = list(opportunities(n, pos, arrivals, not fifo))
            require(len(base) == len(other) == total, "different denominators")

            def add(arm, counts, weight=mass):
                if weight:
                    hist[arm][counts] += weight
                    if pos[0] + 3 <= n:
                        early[arm][str(counts[1])] += weight

            single = sum(k + len(live) == 1 for k, live, _ in base)
            add("current", score(single, 0, total))
            for counts, weight in minimum_distribution(base).items():
                add("guess", counts, weight)
            for arm, limit in (("after", 1), ("parity", 2), ("pair", 2),
                               ("full", n), ("flip", 2)):
                known = sum(x != "M" or k <= limit for k, _, x in base)
                misses = int(arm == "flip")
                add(arm, score(known - misses, misses, total))
            for arm in CHANGED:
                for agree, weight in ((True, matches), (False, mass - matches)):
                    add(arm, reversed_score(other, fifo, agree, arm == "brake"), weight)

    for arm, table in hist.items():
        size = 2 * len(times) * mass
        require(sum(table.values()) == size, "incorrect mass")
        totals = [sum(cnt[i] * weight for cnt, weight in table.items()) for i in range(3)]
        require(min(totals) >= 0 and sum(totals) == total * size, "incorrect totals")
        yield dict(n=n, trained=tag, arm=arm, traces=size, scores=totals,
                   per_trace={"/".join(map(str, s)): v for s, v in table.items()},
                   early_errors=dict(early[arm]))


def coloring():
    # Group the six three-item strings by the first symbol. A color can
    # answer immediately iff all occurrences have the same first symbol.
    three = Counter()
    for colors in product(((0, 0), (0, 1), (1, 0), (1, 1)), repeat=3):
        unique = [sum(bit in pair for pair in colors) == 1 for bit in (0, 1)]
        counts = [1 + int(unique[b]) + int(left != right)
                  for left, right in colors for b in (left, right)]
        three[f"{min(counts)}/{sum(counts)}"] += 1
    # Six unordered pairs of survivors. Two polarities for both agreement
    # and disagreement, chosen independently in each of the six classes.
    merged = {str(24 + 4*k): 2**6 * comb(6, k) for k in range(7)}
    return dict(all_three=dict(three), separate_four={"48": 2**12}, merged_four=merged)


def pair_trials():
    for arm in ("after", "parity", "pair", "full"):
        for tag in ("A", "B"):
            yield dict(arm=arm, trained=tag,
                       separate=[24, 0, 24] if arm == "after" else [48, 0, 0],
                       merged=[24, 0, 24] if arm in ("after", "parity") else [48, 0, 0])


def first_failures():
    # First schedule has both newcomers already present. The trained
    # direction is oldest, with M0 before M1. Reversal selects Z.
    return {
        arm: dict(training="A", start=["M0", "M1"], step=1, additions=[0, 0],
                  order=["L", "Z"], pending=["L", "M0", "M1", "Z"],
                  guess=guess, actual=actual)
        for arm, guess, actual in (("guess", "L", "M0"), ("flip", "M1", "M0"),
                                   ("drift", "M0", "Z"), ("brake", "M0", "Z"))
    }


def check():
    saved = json.loads((HERE / "study.json").read_text(encoding="utf-8"))
    require(set(saved) == {"regular", "batch", "codes", "first_errors"}, "unexpected sections")
    expected = [row for n in range(2, 7) for tag in ("A", "B") for row in accumulate(n, tag)]
    key = lambda r: (r["n"], r["trained"], r["arm"])
    for x, y in zip(sorted(expected, key=key), sorted(saved["regular"], key=key), strict=True):
        require(x == y, f"disagreement at {key(x)}")
    require(saved["batch"] == list(pair_trials()), "batch")
    require(saved["first_errors"] == first_failures(), "first errors")
    codes = coloring()
    require(saved["codes"] == codes, "colorings")

    scores, stops = {}, {}
    for arm in STABLE + CHANGED:
        rows = [r for r in expected if r["arm"] == arm]
        scores[arm] = [sum(r["scores"][i] for r in rows) for i in range(3)]
        require(sum(r["traces"] for r in rows) == 116088, "trace count")
        require(sum(scores[arm]) == 910608, "opportunity count")
    for tag in ("A", "B"):
        subset = [r for r in expected if r["trained"] == tag and r["arm"] == "brake"]
        stops[tag] = dict(sum((Counter(r["early_errors"]) for r in subset), Counter()))
    return dict(scores=scores, early_brake_errors=stops,
                regular_cells=len(expected), batch_cells=len(saved["batch"]),
                witnesses=len(saved["first_errors"]), colorings=codes)


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))
