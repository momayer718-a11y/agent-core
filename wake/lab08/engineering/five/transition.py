"""An invisible change in the other arrival process. Scores are computed outside."""

from collections import Counter
from itertools import product

from measure import METRICS, grade, table
from retry import read
from starter import Site, actions, calendar, compact, play, require, switch


TREATMENTS = ("now", "always", "onlyA", "onlyB", "erase", "one", "three", "keep",
              "double", "old", "flat", "rise", "fall", "wrong", "rotate", "splice", "informed")


def scenarios(n):
    for focal, delta, change in product("AB", (-2, 2), range(1, n + 2)):
        other = "B" if focal == "A" else "A"
        yield Site(1, focal, other, 2, change, n + 1 - change, delta)


def family(c, scale):
    count = c.clash + c.tail - 1
    anchor = "AB".index(c.fixed)

    def reader(shape):
        return lambda h, t: read(h, t, shape, scale)

    trials = {}
    for label in TREATMENTS:
        if label in ("now", "erase"):
            trials[label] = play(c, label)
        elif label in ("one", "three", "keep", "double", "old", "flat", "rise", "fall"):
            trials[label] = play(c, label, reader=reader(label))
        elif label == "wrong":
            trials[label] = play(c, "wrong", reader=reader("fall"))
        elif label == "splice":
            trials[label] = play(c, "splice", fixes=switch(trials["fall"]), reader=reader("fall"))
        else:
            if label == "rotate":
                waits = actions(trials["fall"])[3:]
                waits = waits[-1:] + waits[:-1]
            elif label == "informed":
                waits = [tuple(int(j == anchor and i < c.clash) for j in range(2))
                         for i in range(1, count + 1)]
            else:
                waits = [tuple(int(label in ("always", "only" + k)) for k in "AB")] * count
            trials[label] = play(c, label, forced=[(0, 0)] * 3 + waits)
    for row in trials.values():
        require(all(a == b for a, b in zip(actions(row)[:3], [(0, 0)] * 3)), "lead-in changed")
    return trials


def paired_cost(c, row, ref):
    focal = "AB".index(c.fixed)
    active = actions(row)[3:]
    trial = [i for i, w in enumerate(active, 1) if w[focal] == 0]
    probe = sum(i < c.clash for i in trial)
    lag = sum(w[focal] for i, w in enumerate(active, 1) if i >= c.clash)
    first_good = next((i for i in trial if i >= c.clash), "")
    prices = [sum(f - a for a, _, f in entry) for entry in row]
    extra = [prices[k] - sum(f - a for a, _, f in ref[k]) for k in range(2)]
    return (probe, lag, first_good, extra[focal], extra[1 - focal], max(extra))


def enumerate_words(n):
    """Bit i is an immediate test in position i+1 on the no-change path."""
    hist = Counter()
    for plan in range(2 ** n):
        # Compute losses explicitly at each change point.
        probes = [i + 1 for i in range(n) if plan & 2 ** i]
        worst = 0
        for change in range(1, n + 2):
            early = sum(t < change for t in probes)
            answer = next((t for t in probes if t >= change), n + 1)
            worst = max(worst, early + answer - change)
        hist[len(probes), worst] += 1
    return hist


def extend_words(n):
    """Count words by appending one wait or one immediate test."""
    level = Counter({(0, 0, 0): 1})
    for _ in range(n):
        updated = Counter()
        for (k, tail, loss), copies in level.items():
            updated[k, tail + 1, max(loss, k + tail + 1)] += copies
            updated[k + 1, 0, max(loss, k + 1)] += copies
        level = updated
    hist = Counter()
    for (k, tail, worst), copies in level.items():
        hist[k, worst] += copies
    return hist


EXTRA = "early_tests late_waits first_free_test extra_self extra_other higher_cost".split()


def build(held=False):
    n, scale = (35, 7) if held else (14, 4)
    tag = "long" if held else "short"
    hist = extend_words(n) if held else enumerate_words(n)
    require(sum(hist.values()) == 2 ** n, "missing words")
    metadata, rows, lines = [], [], {}
    groups = {method: [] for method in TREATMENTS}
    cases = list(scenarios(n))
    for i, c in enumerate(cases):
        records = family(c, scale)
        arrivals = "/".join(f"{a}.{b}" for a, b in calendar(c))
        metadata.append((i, c.fixed, c.offset, c.clash, n, scale, arrivals))
        for key, row in records.items():
            code = lines.setdefault(compact(row), len(lines))
            result = grade(records["now"], row)
            details = paired_cost(c, row, records["informed"])
            groups[key].append(dict(zip(METRICS + EXTRA, result + details)))
            rows.append((i, key, code, *result, *details))
    cols = ("both both_clean harmed harmed_both transfer net_harm net acts effect outsideA "
            "outsideB early_tests late_waits extra_self extra_other").split()
    totals = []
    for key, records in groups.items():
        worst = max(r["higher_cost"] for r in records)
        unseen = sum(not r["first_free_test"] and c.tail > 0 for c, r in zip(cases, records))
        steady = {r["early_tests"] for c, r in zip(cases, records) if c.tail == 0}
        totals.append([key, len(records), worst, unseen, "/".join(map(str, sorted(steady))),
                       *(sum(r[k] for r in records) for k in cols)])
    return {
        tag + "_words.csv": table(["tests", "worst", "words"],
                                   ((k, loss, v) for (k, loss), v in sorted(hist.items()))),
        tag + "_cases.csv": table(["id", "focal", "shift", "change", "n", "scale", "arrivals"],
                                   metadata),
        tag + "_traces.csv": table(["trace", "outsideA_queueA_outsideB_queueB"], enumerate(lines)),
        tag + "_runs.csv": table(["id", "policy", "trace", *METRICS, *EXTRA], rows),
        tag + "_summary.csv": table(["policy", "n_cases", "max_extra", "unseen", "steady_tests",
                                    *cols], totals),
    }
