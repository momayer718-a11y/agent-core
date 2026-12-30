"""Independent audit from raw traces and the evaluator's wiring. No detector imports.

The validator may know which source belongs to which site. This checks whether
the blind reader actually recovered that association and how it spent its holds.
"""

import json
from fractions import Fraction
from pathlib import Path

from worlds import CONDITIONS, FAMILIES, SIZE, Machine, reference

HERE = Path(__file__).resolve().parent


def features(readings, columns):
    x = tuple(readings[k] for k in columns)
    return x if len(x) == 1 else (*x, x[0] - x[1])


def reconstruct(family, seed):
    m = Machine(family, seed)
    width = 1 if family == "store" else 2
    wires = {q: m.x[k * width : (k + 1) * width] for k, q in enumerate(m.q)}
    samples = reference(family, seed)["samples"]
    limits = {}
    for q, columns in wires.items():
        points = [features(row["values"], columns) for row in samples]
        limits[q] = [(min(series), max(series)) for series in zip(*points)]
    return wires, limits


def direct(condition, family, seed, wiring, limits):
    dev = Machine(family, seed)
    jobs = []
    for q, result, panel in dev.field(condition):
        jobs.append((q, result, panel))
    queries = [z[0] for z in jobs]
    incorrect = {i for i, z in enumerate(jobs) if z[1] != "ready"}
    panels = [Machine(family, seed).panel()] + [z[2] for z in jobs[:-1]]
    signals = set()
    scalar = set()
    for q, cols in wiring.items():
        for i, panel in enumerate(panels):
            for j, (low, high) in enumerate(limits[q]):
                if not low <= features(panel, cols)[j] <= high:
                    signals.add((q, i))
                    if j < len(cols):
                        scalar.add((q, i))
    variants = {condition: (signals, set())}
    if condition == "wear":
        contradicted = {(queries[i], k) for i in incorrect for k in range(i + 1, SIZE)}
        invisible = {(q, i) for q in wiring for i in range(2, SIZE, 5)}
        variants.update(
            post=(contradicted, set()),
            single=(scalar, set()),
            late=(signals - invisible, invisible),
            blind=(set(), {(q, i) for q in wiring for i in range(SIZE)}),
        )
    return queries, incorrect, variants, panels


def sums(queries, wrong, signal, unknown):
    whole = set(range(len(queries)))
    n = len(queries)
    skipped = {i for i, q in enumerate(queries) if (q, i) in signal | unknown}
    first = min(wrong, default=n)
    q = None if first == n else queries[first]
    caught = (q, first) in signal
    head = 0
    if caught:
        head = 1 + max((k for k in range(first) if (q, k) not in signal), default=-1)
    rate = {
        k: Fraction(len(indexes & skipped), len(indexes))
        for k in set(queries)
        for indexes in [{j for j, x in enumerate(queries) if x == k}]
    }
    return dict(
        jobs=n,
        episodes=1,
        with_error=int(bool(wrong)),
        correct=n - len(wrong),
        wrong=len(wrong),
        pending=0,
        unanswered=0,
        withheld=len(skipped),
        saved=len(wrong & skipped),
        cost=len(skipped - wrong),
        clean=int(not wrong),
        clean_cost=0 if wrong else len(skipped),
        unknown=sum((x, j) in unknown for j, x in enumerate(queries)),
        candidate_holds=len(signal),
        candidate_unknown=len(unknown),
        remaining=len(wrong - skipped),
        kept=len(whole - skipped - wrong),
        hit=int(caught),
        early=int(caught and bool(set(queries[head:first]) - {q})),
        first_unknown=int((q, first) in unknown),
        lead=first - head if caught else 0,
        random_hit=Fraction(len(skipped) if wrong else 0, n),
        random_saved=Fraction(len(skipped) * len(wrong), n),
        location_hit=Fraction(sum(t == first for _, t in signal), 4),
        stratified_hit=rate.get(q, 0),
        stratified_saved=sum(rate[queries[i]] for i in wrong),
    )


def check(path, seeds):
    data = json.loads((HERE / path).read_bytes())
    report = {}
    for f in FAMILIES:
        actual = {arm: {} for arm in data[f]["data"]}
        measures = dict(cleared=0, never=0, inside_scalar=0, wrong_on_first_use=0)
        example = {}
        for seed in seeds:
            wiring, limits = reconstruct(f, seed)
            for condition in CONDITIONS:
                queries, wrong, variants, panels = direct(
                    condition, f, seed, wiring, limits
                )
                for arm, (warning, unknown) in variants.items():
                    values = sums(queries, wrong, warning, unknown)
                    for k, v in values.items():
                        actual[arm][k] = actual[arm].get(k, 0) + v
                if condition != "wear" or not wrong:
                    continue
                t = min(wrong)
                name = queries[t]
                previous = [i for i in range(t) if queries[i] == name]
                if not previous:
                    measures["wrong_on_first_use"] += 1
                signal = variants["wear"][0]
                if (name, t) in signal:
                    if (name, t) not in variants["single"][0]:
                        measures["inside_scalar"] += 1
                        kind = "pair_only"
                    else:
                        kind = "visible"
                else:
                    kind = (
                        "cleared"
                        if any((name, k) in signal for k in range(t))
                        else "never"
                    )
                    measures[kind] += 1
                if kind not in example:
                    example[kind] = dict(
                        seed=seed,
                        query=name,
                        position=t + 1,
                        limits=limits[name],
                        sequence=[
                            dict(
                                after=i,
                                values=features(panels[i], wiring[name]),
                                warned=(name, i) in signal,
                            )
                            for i in [0] + [j + 1 for j in previous]
                        ],
                    )
        for arm, expected in data[f]["data"].items():
            expected = {k: Fraction(v) for k, v in expected.items()}
            assert expected == actual[arm], (
                f,
                arm,
                set(expected.items()) ^ set(actual[arm].items()),
            )
        report[f] = {"misses": measures, "examples": example}
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    print(
        json.dumps(
            {
                "development": check("dev.json", range(41, 47)),
                "held": check("counts.json", range(7101, 7229)),
            },
            indent=2,
        )
    )
