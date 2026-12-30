"""Direct reconstruction from descendant masks and physical world sets.

The six-node stream is derived without importing any predictor, scoring code
or production module. Only the separate nine-node transfer calls predict.
"""

from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def ordered_graphs(labels):
    options = [[]]
    rows = []
    for label in labels:
        rows.append(options)
        options = options + [deps + [label] for deps in options]
    for parents in product(*rows):
        if sum(not p for p in parents) >= 3:
            yield dict(zip(labels, parents))


def family():
    for left, right in product(("a", "d"), ("b", "f")):
        yield {"a": [], "b": [], "c": [], "d": ["a"], "e": [left], "f": ["b"],
               "g": [right], "h": ["e", "g"], "i": ["c"]}


def descendants(graph):
    bits = {k: 1 << i for i, k in enumerate(graph)}
    reach = bits.copy()
    while True:
        previous = reach.copy()
        for child, deps in graph.items():
            for parent in deps:
                reach[parent] |= previous[child]
        if previous == reach:
            return bits, reach


def exact(possible, sources):
    # All values and all ties are obtained by physically enumerating worlds.
    limits = {s: [min(vals), max(vals)] for s, vals in zip(sources, zip(*possible))}
    winners = [s for i, s in enumerate(sources) if all(row[i] == max(row) for row in possible)]
    return dict(bounds=limits, certain=winners)


def empty_scores():
    return {mode: dict(correct=0, wrong=0, abstain=0, outside_any=0, wrong_inside=0)
            for mode in ("joint", "box")}


def record(counts, prediction, sources, row):
    for mode, tally in counts.items():
        pick = prediction[mode]["certain"]
        ranges = prediction[mode]["bounds"]
        outside = any(not ranges[k][0] <= v <= ranges[k][1] for k, v in zip(sources, row))
        tally["outside_any"] += outside
        if not pick:
            tally["abstain"] += 1
        elif row[sources.index(pick[0])] == max(row):
            tally["correct"] += 1
        else:
            tally["wrong"] += 1
            tally["wrong_inside"] += not outside


def encode(record):
    return (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def evaluate(graphs, *, transfer=None):
    digests = [sha256(), sha256()]
    cases = {k: empty_scores() for k in ("at_most_one_relevant", "split", "same")}
    limited = empty_scores()
    counts = dict(graphs=0, observations=0, transitions=0, per_region_allowed=0,
                  single_change_allowed=0, different_predictions=0)
    example = None
    for graph in graphs:
        counts["graphs"] += 1
        bits, reach = descendants(graph)
        sources = sorted(s for s in graph if not graph[s])
        now = {v: [s for s in sources if reach[s] & bit] for v, bit in bits.items()}
        private = {s: sum(bit for v, bit in bits.items() if now[v] == [s]) for s in sources}
        hidden = {0: 0}
        for v in graph:
            if graph[v]:
                hidden.update({h | bits[v]: blocked | reach[v] for h, blocked in hidden.items()})
        # Each single-source clearance frees its exclusive descendants minus
        # descendants of any local problem, counting the source itself.
        gains = {h: tuple((private[s] & ~down).bit_count() for s in sources)
                 for h, down in hidden.items()}
        histories = defaultdict(list)
        for p in (sources if transfer is None else ["c"]):
            for h, down in hidden.items():
                note = tuple(sorted(k for k, b in bits.items() if not b & (down | reach[p])))
                histories[note].append(h)

        counts["observations"] += len(histories)
        digests[0].update(encode([graph, now, sorted(histories)]))
        current = exact(set(gains.values()), sources)
        answers = []
        for note in sorted(histories):
            known = [s for s in sources if s in note]
            shifts = {d: tuple((private[s] & d).bit_count() for s in known) for d in hidden}
            prior = histories[note]
            fixed = {gains[h] for h in prior}
            joint = {gains[h ^ d] for h in prior for d in hidden if d.bit_count() <= 1}
            box = {gains[h ^ d] for h in prior for d in hidden if max(shifts[d]) <= 1}
            expected = dict(current=current, fixed=exact(fixed, sources),
                            joint=exact(joint, sources), box=exact(box, sources))
            actual = expected if transfer is None else transfer(graph, now, list(note))
            if transfer is not None:
                counts["different_predictions"] += actual != expected
            answers.append(actual)
            for h in prior:
                for delta, distribution in shifts.items():
                    counts["transitions"] += 1
                    row = gains[h ^ delta]
                    counts["single_change_allowed"] += delta.bit_count() <= 1
                    if max(distribution) <= 1:
                        counts["per_region_allowed"] += 1
                        record(limited, actual, sources, row)
                    if delta.bit_count() != 2:
                        continue
                    category = ("at_most_one_relevant" if sum(distribution) <= 1 else
                                "same" if max(distribution) == 2 else "split")
                    scores = cases[category]
                    before = scores["joint"]["wrong_inside"]
                    record(scores, actual, sources, row)
                    if transfer and category == "split" and scores["joint"]["wrong_inside"] > before and example is None:
                        example = dict(graph=graph, earlier_clear=list(note),
                                       hidden=sorted(k for k, bit in bits.items() if h & bit),
                                       flips=sorted(k for k, bit in bits.items() if delta & bit),
                                       before=dict(zip(sources, gains[h])), after=dict(zip(sources, row)),
                                       joint=actual["joint"], box=actual["box"])
        digests[1].update(encode(answers))

    data = dict(counts=counts, two_flips=cases, at_most_one_per_region=limited)
    if transfer:
        data["first_split_reversal"] = example
    else:
        del counts["different_predictions"]
        data["derived_sha256"] = dict(zip(("inputs", "predictions"), [h.hexdigest() for h in digests]))
    return data


def measure(original, n=6):
    labels = ("z", "A", "x", "B", "m", "1")[:n]
    data = evaluate(ordered_graphs(labels))
    data["stream_matches"] = {k: value == original["stream_sha256"][k]
                              for k, value in data["derived_sha256"].items()}
    data["two_flip_scores_match"] = all(
        sum(scores[mode][name] for scores in data["two_flips"].values())
        == original["by_flips"]["2"]["methods"][mode][name]
        for mode in ("joint", "box") for name in ("correct", "wrong", "abstain"))
    return data


def nine():
    from forecast import predict
    result = evaluate(family(), transfer=predict)
    if result["counts"]["transitions"] != 4 * 64 * 64:
        raise AssertionError("family count")
    return result


if __name__ == "__main__":
    record = json.loads(Path(__file__).with_name("holdout.json").read_bytes())
    print(json.dumps(dict(six=measure(record), nine=nine()), indent=2, sort_keys=True))
