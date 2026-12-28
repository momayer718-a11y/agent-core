"""Frozen reader audit. Run python3.12 -B -m capability_discovery.challenge."""

import json
from collections import Counter
from dataclasses import dataclass
from functools import partial
from random import Random
from typing import NamedTuple

from .calibration import batch, samples
from .lab import iris, pine
from .viewpoint.study import worlds
from .viewpoint.world import ACTIONS, FIT, POSITIONS, REST, TEST, Rig, cards

SEEDS = tuple(range(93461, 93477))
LIMITS = (0, 8, 16)


@dataclass(frozen=True)
class SingleFlip(Rig):
    """One physical camera flips its low bit, including nuisance readings."""

    position: int = 0

    def read(self, card, action):
        v = super().read(card, action)
        if (
            v >= 0
            and action != REST
            and self.positions[ACTIONS.index(action)] == self.position
        ):
            return v ^ 1
        return v


def conditions(base):
    for name, (current, test) in worlds(base).items():
        yield name, current, test
    for position in POSITIONS:
        rig = SingleFlip(base.positions, position=position)
        yield "single_flip", rig, rig


def contrast(history, pool, ask, limit, *, shared):
    """Analytic controls. Assume two binary target channels and known XOR codes."""
    table = {}
    sign = None
    for cue in sorted({row["cue"] for row in pool}):
        rows = [(i, r) for i, r in enumerate(pool) if r["cue"] == cue]
        keys = sorted(
            k for k in rows[0][1]["frame"] if {r["frame"][k] for _, r in rows} == {0, 1}
        )
        if len(keys) != 2:
            continue
        a, b = keys
        first = [(i, r["frame"]) for i, r in rows if r["goal"] == 0]
        same = next(((i, f) for i, f in first if f[a] == f[b]), None)
        different = next(((i, f) for i, f in first if f[a] != f[b]), None)
        if same is None or different is None:
            continue
        if not shared or sign is None:
            if limit < 2:
                break
            i, frame = same
            sign = ask(i) ^ frame[a]
            limit -= 1
        if not limit:
            break
        i, frame = different
        if ask(i) ^ sign != frame[a]:
            a, b = b, a
        limit -= 1
        table[cue, 0] = a, sign
        if shared:
            table[cue, 1] = b, sign
        elif limit:
            second = next(((i, r["frame"]) for i, r in rows if r["goal"] == 1), None)
            if second is not None:
                i, frame = second
                table[cue, 1] = b, ask(i) ^ frame[b]
                limit -= 1

    def read(cue, goal, take):
        if (cue, goal) not in table:
            return None
        key, sign = table[cue, goal]
        val = take(key)
        return val ^ sign if val in (0, 1) else None

    return read


METHODS = {
    "iris": iris.calibrate,
    "pine": pine.calibrate,
    "shared": partial(contrast, shared=True),
    "local": partial(contrast, shared=False),
}


class Violation(ValueError):
    pass


def _one(reader, rig, card, goal, check):
    # New lexical lifetime per request. A retained callback never reopens.
    active = True
    action = None

    def take(key):
        nonlocal action
        check(active, "expired take")
        check(action is None, "second take")
        check(type(key) is str and key in ACTIONS, "invalid action")
        action = key
        return rig.read(card, key)

    try:
        answer = reader(rig.front(card)[0], goal, take)
    finally:
        active = False
    check(
        answer is None or (type(answer) is int and answer in (0, 1)), "invalid answer"
    )
    return action, answer


def observe(method, data, labels, rig, requests):
    """Release calibration labels only on request. Commit every answer before scoring."""
    active = True
    asked = []
    failed = None

    def check(ok, reason):
        nonlocal failed
        if not ok:
            failed = failed or reason
        if failed:
            raise Violation(failed)

    def ask(i):
        check(active, "expired ask")
        check(type(i) is int and 0 <= i < len(labels), "invalid index")
        check(len(asked) < data["limit"], "label limit")
        asked.append(i)
        return labels[i]

    def fresh(key):
        return [dict(row, frame=row["frame"].copy()) for row in data[key]]

    try:
        reader = method(fresh("history"), fresh("pool"), ask, data["limit"])
    finally:
        active = False
    check(callable(reader), "invalid reader")
    answers = [_one(reader, rig, card, goal, check) for card, goal in requests]
    return asked, answers


class Score(NamedTuple):
    correct: int
    wrong: int
    unknown: int
    labels: int
    actions: int
    batches_with_errors: int


def score(observations, requests):
    asked, answers = observations
    correct = wrong = unknown = actions = 0
    for (card, goal), (key, answer) in zip(requests, answers, strict=True):
        actions += key is not None
        if answer is None:
            unknown += 1
        elif answer == card.truth(goal):
            correct += 1
        else:
            wrong += 1
    return Score(correct, wrong, unknown, len(asked), actions, int(wrong > 0))


def histories(base, seed, full):
    # Do not reshuffle the current pool when the historical sample size changes.
    old = samples(base, FIT, Random(seed + 100000), coupled=True)
    return {"full": full, "coupled": [dict(row, label=y) for row, y in old]}


def agreement(trials, requests):
    """Compare separate traces after the fact. This is not an eligible reader."""
    counts = Counter()
    iris_rows, pine_rows = trials["iris"][1], trials["pine"][1]
    for (a, x), (b, y), (card, goal) in zip(
        iris_rows, pine_rows, requests, strict=True
    ):
        if x is None or y is None:
            counts["at_least_one_unknown"] += 1
        elif x != y:
            counts["disagree"] += 1
        elif x == card.truth(goal):
            counts["both_correct"] += 1
        elif a == b:
            counts["both_wrong_same_action"] += 1
        else:
            counts["both_wrong_different_actions"] += 1
    return counts


def run(seeds=SEEDS):
    paired = Counter()
    results = {}
    counts = {}
    for seed in seeds:
        base = Rig.shuffled(seed)
        requests = [(c, g) for c in cards(TEST) for g in (0, 1)]
        Random(seed + 200000).shuffle(requests)
        for world, current, test in conditions(base):
            counts[world] = counts.get(world, 0) + 1
            by_history = results.setdefault(world, {})
            data, labels = batch(base, current, seed + 100000, 0)
            for history, rows_old in histories(base, seed, data["history"]).items():
                data["history"] = rows_old
                rows = by_history.setdefault(history, {})
                for j, limit in enumerate(LIMITS):
                    data["limit"] = limit
                    trials = {
                        name: observe(method, data, labels, test, requests)
                        for name, method in METHODS.items()
                    }
                    for name, trial in trials.items():
                        totals = rows.setdefault(
                            name, [[0] * len(Score._fields) for _ in LIMITS]
                        )
                        result = score(trial, requests)
                        for i, n in enumerate(result):
                            totals[j][i] += n
                    if (world, history, limit) == ("single_flip", "coupled", 8):
                        paired.update(agreement(trials, requests))
    return {
        "kind": "synthetic_paired_totals",
        "seeds": seeds,
        "batches_per_cell": counts,
        "requests_per_batch": 2 * sum(1 for _ in cards(TEST)),
        "limits": LIMITS,
        "columns": Score._fields,
        "results": results,
        "iris_pine_single_flip_coupled_8": dict(paired),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
