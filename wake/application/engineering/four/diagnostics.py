"""Post-run diagnostics. No answer from this module enters a live decision."""

import json
from collections import Counter, defaultdict
from unittest import TestCase

from narrowing import history
from setup_field import project

CHECK = TestCase()


def _key(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _prior(record, before):
    sample, form = record["traces"][0], record["case"]
    prefix = [[k+1, int(sample[-1][k]), int(form["offers"][k]),
               int(sample[6][k]), int(sample[7][k])] for k in range(before-1)]
    return project(prefix, before)


def _groups(data, timing, kind, method):
    # This retrospective ceiling uses the tested distribution and its true labels.
    # Even the membership of the closed family is not supplied in the field.
    buckets = defaultdict(lambda: defaultdict(list))
    for entry, timed in zip(data, timing):
        case, t = entry["case"], timed["T"]
        if case["kind"] != kind or case["gate"] != "direct" or t is None:
            continue
        CHECK.assertIn(timed["effect"], ["L", "R"])
        CHECK.assertLess(_first_change(entry, timed["effect"]), t)
        base = ["A", "B"] if method == "all_spans" else ["J", "K"]
        for label, observed in _prior(entry, t).items():
            naming, mode = label.split(".")
            names = base if naming == "plain" else base[::-1]
            expected = names[int(timed["effect"] == "R")]
            char = entry["paths"][label][method][t-1]
            bucket = buckets[mode][_key([t, observed])]
            bucket.append((expected, char, timed["physical"], timed["loads"], t))
    counts = {}
    for mode, table in buckets.items():
        stats = Counter()
        for group in table.values():
            truth = Counter(x[0] for x in group)
            guesses = {x[1] for x in group}
            CHECK.assertEqual(len(guesses), 1)
            mark, = guesses
            stats["n"] += len(group)
            stats["classes"] += 1
            stats["forced_best"] += max(truth.values())
            if len(truth) > 1:
                stats["incompatible_classes"] += 1
                stats["incompatible_rows"] += len(group)
                CHECK.assertIn(mark, "*-")
            else:
                stats["unopposed_rows"] += len(group)
            if mark in "*-":
                stats["silent"] += len(group)
                for _, _, physical, refill, boundary in group:
                    if physical is None or physical >= boundary:
                        stats["same_pulls"] += 1
                    elif refill is None or refill >= boundary:
                        stats["same_refills_only"] += 1
                    else:
                        stats["different_refills"] += 1
                if len(truth) == 1:
                    stats["unopposed_silent"] += len(group)
            else:
                CHECK.assertEqual(set(truth), {mark})
                stats["named"] += len(group)
        counts[mode] = dict(stats)
    return counts


def _first_change(record, effect):
    base = record["traces"][0][-1]
    muted = record["traces"][1 if effect == "L" else 2][-1]
    return next(i for i, (x, y) in enumerate(zip(base, muted), 1) if x != y)


def _gap_at_four(record):
    # A post-hoc inspection of the first two external requests of each crossed pair.
    row = record["traces"][0]
    bounds = []
    for line in (6, 7):
        candidates = [0]
        for end in range(1, 5):
            if int(row[line][end-1]) < int(record["case"]["offers"][end-1]):
                for start in range(end):
                    confirmed = row[-1][start:end].count("1")
                    placed = sum(map(int, row[line][start:end]))
                    candidates.append(confirmed - placed)
        bounds.append(max(candidates))
    return bounds


def summarize(dev, dev_times, new, new_times, pairs):
    out = {}
    for kind in ("queue", "slots"):
        groups = _groups(new, new_times, kind, "allow_two")
        dev_groups = _groups(dev, dev_times, kind, "all_spans")
        tight, aliases, reversals, workload = [], [], [], []
        for pair in pairs:
            if pair["kind"] != kind:
                continue
            i, j = pair["indices"]
            if _gap_at_four(new[i]) == _gap_at_four(new[j]) == pair["depths"]:
                tight.append([i, j])
        index = {_key(row["case"]): i for i, row in enumerate(new)}
        for i, record in enumerate(new):
            form = record["case"]
            if form["kind"] != kind or form["gate"] != "direct":
                continue
            j = index[_key(form | {"gate": "outside"})]
            if (record["seal"] == new[j]["seal"]
                    and record["traces"][0] == new[j]["traces"][0]
                    and new_times[j]["effect"] == "none"):
                aliases.append([i, j])
            t = new_times[i]["T"]
            path = record["paths"]["plain.all"]
            if form["depth"] == 1 and t:
                ids = {"*": ["J", "K"], "J": ["J"], "K": ["K"], "-": []}
                h = history([{"before": k, "sources": ids[c]}
                             for k, c in enumerate(path["all_spans"], 1)])
                if h["first"] and h["lost"] and h["lost"] <= t:
                    reversals.append([i, h])
                if form["local"] == "1110011111111111":
                    wanted = "J" if new_times[i]["effect"] == "L" else "K"
                    workload.append([i, path["allow_one"][t-1] == wanted,
                                     path["most"][t-1] == wanted])
        out[kind] = {"tight_after_four": tight, "outside_aliases": aliases,
                     "unique_then_empty_plain_dry": reversals, "busy_neighbor_plain_dry": workload,
                     "dev_groups": dev_groups, "new_groups": groups}
    return out
