"""Blind transfer of a clear-set note, followed by exhaustive scoring."""

from hashlib import sha256
from io import BytesIO
from itertools import combinations, product
import json
from math import comb
from pathlib import Path
import subprocess
import sys

from forecast import remember
from frontier import locate

LABELS = ("z", "A", "x", "B", "m", "1")
METHODS = ("current", "fixed", "box", "joint")

# The fresh process sees one graph, its current map and distinct clear sets.
# It receives no earlier maps, local problems, multiplicities or outcomes.
WORKER = """
import json, runpy, sys
predict = runpy.run_path("forecast.py")["predict"]
for line in sys.stdin.buffer:
    graph, now, notes = json.loads(line)
    baseline = predict(graph, now)["current"]
    rows = [predict(graph, now, note) for note in notes]
    if any(row["current"] != baseline for row in rows):
        raise ValueError("current-only rule used history")
    print(json.dumps(rows, sort_keys=True, separators=(",", ":")))
"""


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def graphs(n):
    labels = LABELS[:n]
    for masks in product(*(range(1 << i) for i in range(n))):
        if masks.count(0) >= 3:
            yield {key: [w for j, w in enumerate(labels) if mask & (1 << j)]
                   for key, mask in zip(labels, masks)}


def subsets(items):
    for k in range(len(items) + 1):
        for part in combinations(items, k):
            yield frozenset(part)


def prepare(graph):
    sources = sorted(k for k in graph if not graph[k])
    internal = sorted(set(graph) - set(sources))
    now = locate(graph, sources)
    groups = {}
    earlier = set()
    for hidden in subsets(internal):
        require(locate(graph, sources + sorted(hidden)) == now, "current map depends on hidden state")
        for p in sources:
            previous = locate(graph, [p, *sorted(hidden)])
            note = tuple(remember(previous))
            groups.setdefault(note, []).append(hidden)
            earlier.add(tuple(tuple(v) for v in previous.values()))
    return sources, internal, now, groups, len(earlier)


def predictions(prepared):
    stream = BytesIO()
    for graph, (_, _, now, groups, _) in prepared:
        line = json.dumps([graph, now, sorted(groups)], sort_keys=True, separators=(",", ":"))
        stream.write((line + "\n").encode("ascii"))
    payload = stream.getvalue()
    result = subprocess.run([sys.executable, "-IBS", "-c", WORKER],
                            cwd=Path(__file__).resolve().parent, input=payload,
                            stdout=subprocess.PIPE, check=True)
    require(result.stdout.count(b"\n") == len(prepared), "response count")
    return BytesIO(result.stdout), dict(inputs=sha256(payload).hexdigest(),
                                        predictions=sha256(result.stdout).hexdigest())


def truth(graph, sources, internal):
    # Compute only after the prediction process has finished. Recheck each
    # transition independently by intersecting its inclusive ancestor set.
    cones = {}
    for key in graph:
        cones[key] = {key}
        for dep in graph[key]:
            cones[key].update(cones[dep])
    gains, informed = {}, {}
    for hidden in subsets(internal):
        missing = set(sources) | hidden
        sizes = {s: sum(scope & missing == {s} for scope in cones.values()) for s in sources}
        informed[hidden] = min(sources, key=lambda s: (-sizes[s], s))
        row = {}
        for source in sources:
            later = locate(graph, sorted(missing - {source}))
            released = {k for k, causes in later.items() if not causes}
            require(released == {k for k, scope in cones.items() if scope & missing == {source}},
                    "release mismatch")
            row[source] = len(released)
        gains[hidden] = row
    return gains, informed


def best(row):
    high = max(row.values())
    return {s for s, value in row.items() if value == high}


def oracle(rows):
    certain = set.intersection(*(best(row) for row in rows))
    bounds = {s: [min(r[s] for r in rows), max(r[s] for r in rows)] for s in rows[0]}
    return dict(bounds=bounds, certain=sorted(certain))


def new_scores():
    return dict(scenes=0, candidates=0, full_information_correct=0,
                methods={m: dict(correct=0, wrong=0, abstain=0, outside=0, unsafe_set=0)
                         for m in METHODS})


def score(trial, forecast, row, informed):
    trial["scenes"] += 1
    trial["candidates"] += len(row)
    optimal = best(row)
    trial["full_information_correct"] += informed in optimal
    for name, record in trial["methods"].items():
        action = forecast[name]["certain"]
        bounds = forecast[name]["bounds"]
        record["outside"] += sum(not bounds[s][0] <= row[s] <= bounds[s][1] for s in row)
        record["unsafe_set"] += not set(action) <= optimal
        if not action:
            record["abstain"] += 1
        elif action[0] in optimal:
            record["correct"] += 1
        else:
            record["wrong"] += 1


def measure(n=6):
    prepared = [(g, prepare(g)) for g in graphs(n)]
    responses, receipts = predictions(prepared)
    totals = {str(i): new_scores() for i in range(3)}
    counts = dict(graphs=len(prepared), earlier_maps=0, notes=0, ambiguous_gains=0,
                  no_shared_optimum=0, joint_extra_answers=0, joint_extra_sets=0)
    mismatches = dict(current=0, fixed=0, joint=0, box_bounds=0, box_unsound=0)
    examples = {}
    for (graph, (sources, internal, now, groups, old_count)), line in zip(prepared, responses, strict=True):
        gains, informed = truth(graph, sources, internal)
        counts["earlier_maps"] += old_count
        counts["notes"] += len(groups)
        expected_now = oracle(list(gains.values()))
        answers = json.loads(line)
        for note, answer in zip(sorted(groups), answers, strict=True):
            worlds = groups[note]
            stable = oracle([gains[h] for h in worlds])
            expanded = set(worlds)
            expanded.update(h ^ {v} for h in worlds for v in internal)
            robust = oracle([gains[h] for h in expanded])
            mismatches["current"] += answer["current"] != expected_now
            mismatches["fixed"] += answer["fixed"] != stable
            mismatches["joint"] += answer["joint"] != robust
            mismatches["box_bounds"] += answer["box"]["bounds"] != robust["bounds"]
            box = set(answer["box"]["certain"])
            joint = set(answer["joint"]["certain"])
            mismatches["box_unsound"] += not box <= set(robust["certain"])
            counts["ambiguous_gains"] += any(lo != hi for lo, hi in stable["bounds"].values())
            counts["no_shared_optimum"] += not stable["certain"]
            counts["joint_extra_sets"] += bool(joint - box)
            counts["joint_extra_answers"] += bool(joint and not box)
            context = dict(graph=graph, earlier_clear=list(note), now=now)

            if joint and not box and "joint_only" not in examples:
                examples["joint_only"] = dict(context, prediction=answer, exact=robust)
            if not stable["certain"] and "same_observation" not in examples:
                for a, b in combinations(worlds, 2):
                    if best(gains[a]).isdisjoint(best(gains[b])):
                        examples["same_observation"] = dict(
                            context, hidden=[sorted(a), sorted(b)], gains=[gains[a], gains[b]], exact=stable)
                        break

            for old in worlds:
                for k in range(3):
                    for flips in combinations(internal, k):
                        changed = old.symmetric_difference(flips)
                        row = gains[changed]
                        score(totals[str(k)], answer, row, informed[changed])
                        mode = "fixed" if k == 1 else "joint"
                        name = mode + "_wrong_after_" + str(k)
                        action = answer[mode]["certain"]
                        if k and action and action[0] not in best(row) and name not in examples:
                            examples[name] = dict(context, before=sorted(old), flips=list(flips),
                                                  after=sorted(changed), chosen=action[0],
                                                  gains_before=gains[old], gains_after=row,
                                                  prediction=answer[mode])

    # Independently count graphs by the number of zero-parent vertices.
    distribution = [1]
    for i in range(n):
        following = [0] * (i + 2)
        for m, number in enumerate(distribution):
            following[m] += number * (2 ** i - 1)
            following[m + 1] += number
        distribution = following
    require(sum(distribution[3:]) == len(prepared), "source counts")
    for k in range(3):
        weights = {m: distribution[m] * m * 2 ** (n - m) * comb(n - m, k)
                   for m in range(3, n + 1)}
        trial = totals[str(k)]
        require(trial["scenes"] == sum(weights.values()), "trial count")
        require(trial["candidates"] == sum(m * w for m, w in weights.items()), "candidate count")
        for record in trial["methods"].values():
            require(sum(record[x] for x in ("correct", "wrong", "abstain")) == trial["scenes"],
                    "score denominator")
    return dict(nodes=n, groups=counts, by_flips=totals, oracle_mismatches=mismatches,
                examples=examples, stream_sha256=receipts)


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
