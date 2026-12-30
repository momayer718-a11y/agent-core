"""Discover candidates on repeating workloads, then check all future workloads."""

from collections import Counter
from itertools import combinations, product
from pathlib import Path

from observe import group
from service import LAYOUTS, INPUTS, Futures, Plant, csv, digits

FILES = ("cycles", "layouts", "cold_pairs", "cold_scores", "refinement")
MODES = ("capacity", "totals", "trace")


def samples(p):
    # Only names and total capacities are public to the observer. Script order
    # is the same for all versions. The permutation does not encode a ranking.
    key = {c: f"V{(37 * i + 7) % 81:02d}" for i, c in enumerate(LAYOUTS)}
    logs = [("version", "total", "request_period", "outcomes")]
    streams = {}
    scripts = tuple(product(INPUTS, repeat=4))
    for c in LAYOUTS:
        code = key[c]
        series = tuple(p.run(p.start[c], pattern * 8)[1] for pattern in scripts)
        streams[code] = sum(c), series
        for pattern, output in zip(scripts, series):
            logs.append((code, sum(c), digits(pattern), digits(output)))
    return key, streams, csv(logs)


def records():
    p = Plant()
    version, records, cycles = samples(p)
    proposed = group(records)
    truth = Futures(p)
    layouts = [("layout", "version", "total", "states", "reachable", *MODES, "equivalence")]
    pairs = [("left", "right", *MODES, "equivalent", "length", "witness", "out_left", "out_right")]
    scores = {mode: Counter() for mode in MODES}
    levels = [("horizon", "all_classes", "empty_classes", "pairs_still_equal")]
    for t, level in enumerate(truth.levels):
        counts = Counter(level[s] for s in p.start.values())
        levels.append((t, len(set(level)), len(counts), sum(n * (n - 1) // 2 for n in counts.values())))
    canonical = {}
    for c in LAYOUTS:
        tag = version[c]
        equiv = canonical.setdefault(truth.kind[p.start[c]], digits(c))
        layouts.append((digits(c), tag, sum(c), sum(b == c for b, _ in p.states),
                        len(p.reachable(c)), *(proposed[m][tag] for m in MODES), equiv))
    for c, d in combinations(LAYOUTS, 2):
        i, j = p.start[c], p.start[d]
        trial = truth.witness(i, j)
        equivalent = truth.kind[i] == truth.kind[j]
        guesses = {}
        for mode in MODES:
            classes = proposed[mode]
            yes = classes[version[c]] == classes[version[d]]
            scores[mode][yes, equivalent] += 1
            guesses[mode] = int(yes)
        if trial:
            a = p.run(i, trial)[1]
            b = p.run(j, trial)[1]
            assert a[:-1] == b[:-1] and a[-1] != b[-1] and not equivalent
        else:
            assert equivalent
            a = b = ()
        pairs.append((digits(c), digits(d), *guesses.values(), int(equivalent), len(trial),
                      digits(trial) or "-", digits(a) or "-", digits(b) or "-"))
    summary = [("mode", "classes", "correct_yes", "false_yes", "false_no", "correct_no")]
    for mode, counts in scores.items():
        summary.append((mode, len(set(proposed[mode].values())), counts[True, True],
                        counts[True, False], counts[False, True], counts[False, False]))
    return (cycles, csv(layouts), csv(pairs), csv(summary), csv(levels))


if __name__ == "__main__":
    for name, content in zip(FILES, records(), strict=True):
        print(name, content.count("\n") - 1, len(content))
        Path(name + ".csv").write_text(content, encoding="utf-8")
