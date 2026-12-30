"""Blind reordering of an existing pre-request warning vector. Research only."""

import json
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import permutations
from pathlib import Path

from corework.returning import ReturnGuard
from drift import changes
from study import observed, readings, tally, train
from worlds import FAMILIES, SIZE, Machine, reference, rng

HERE = Path(__file__).resolve().parent
IDENTITY = tuple(range(4))
ALL = tuple(permutations(IDENTITY))
FRESH = range(40101, 40133)
DEV = range(41, 47)
METHODS = ("fixed", "move", "lag", "given")


def exchange(current, query, movement):
    if query is None or len(movement) != 1:
        return
    group = movement[0]
    prior = next(q for q, g in current.items() if g == group)
    current[query], current[prior] = current[prior], current[query]


def child():
    # Only normal samples, the previous query and the current panel arrive here.
    for line in sys.stdin:
        obj = json.loads(line)
        if isinstance(obj, dict):
            guard = ReturnGuard(obj)
            groups = guard.info["groups"]
            assert all(groups.values())
            previous = older = None
            fixed = {q: q for q in groups}
            move, lag = fixed.copy(), fixed.copy()
            step = 0
            reply = groups
        else:
            last, values = obj
            changed = [] if previous is None else changes(groups, previous, values)
            exchange(move, last, changed)
            exchange(lag, older, changed)
            previous = values
            older = last
            raw = observed(guard.scan(readings(values, step), step + 1))
            assert set(raw.values()) <= {"pass", "hold"}
            step += 1
            reply = [raw, move, lag, changed]
        print(json.dumps(reply, separators=(",", ":")), flush=True)


def send(p, obj):
    print(json.dumps(obj, separators=(",", ":")), file=p.stdin, flush=True)
    reply = p.stdout.readline()
    assert reply
    return json.loads(reply)


def episode(p, family, seed, order, mode, ref, answers):
    plant = Machine(family, seed)
    spare = Machine(family, seed)
    groups = send(p, ref)
    labels = plant.q
    assert set(groups) == set(labels) and set(answers.values()) == {"ready"}
    fixed = {q: q for q in labels}
    route = rng(seed, "every_assignment")
    previous = None
    rows = []
    panel = plant.panel()
    seen = {}
    for i in range(1, SIZE + 1):
        raw, move, lag, changed = send(p, [previous, panel])
        if previous is not None and len(changed) == 1:
            seen[previous] = (i - 1, changed[0])
        actual = IDENTITY
        if i >= plant.onset:
            actual = route.choice(ALL) if mode == "shuffled" else order
        given = {q: labels[actual[j]] for j, q in enumerate(labels)}
        maps = dict(zip(METHODS, (fixed, move, lag, given), strict=True))
        decisions = {}
        for name, by in maps.items():
            assert by.keys() == fixed.keys() and set(by.values()) == set(fixed)
            vector = {q: raw[g] for q, g in by.items()}
            assert Counter(vector.values()) == Counter(raw.values())
            decisions[name] = vector
        # No request, demand, or outcome has been drawn at this point.
        index = plant.schedule.randrange(4)
        q = labels[index]
        _, y, panel = plant.draw(actual[index], "wear" if mode == "shuffled" else mode)
        _, z, _ = spare.draw(index, "wear")
        rows.append((q, answers[q], y, z, decisions, maps, seen.copy(), i))
        previous = q
    return rows, plant.target, plant.onset


def summarize(rows, onset, shadow):
    jobs = [(r[0], r[1], r[3 if shadow else 2]) for r in rows]
    t = next((i for i, (_, a, y) in enumerate(jobs) if a != y), None)
    out = {}
    for method in METHODS:
        actual_method = "fixed" if shadow and method == "given" else method
        alerts = [r[4][actual_method] for r in rows]
        counts = tally(jobs, alerts)
        counts["right"] = counts["right_direct"] = counts["all_right"] = 0
        if t is not None:
            q, _, _, _, _, by, seen, _ = rows[t]
            truth = by["fixed" if shadow else "given"]
            counts["right"] = int(by[actual_method][q] == truth[q])
            counts["all_right"] = int(by[actual_method] == truth)
            witness, at = seen.get(q, (-1, None))
            counts["right_direct"] = int(
                bool(counts["right"] and witness >= onset and at == truth[q])
            )
        out[method] = counts
    return out


def clean(c):
    return {k: str(v) if isinstance(v, Fraction) else v for k, v in c.items()}


def collect(p, family, seeds):
    data = defaultdict(lambda: {name: Counter() for name in METHODS})
    paired = defaultdict(Counter)
    examples = {}
    for seed in seeds:
        _, answers = train(family, seed)
        ref = reference(family, seed)
        cases = [
            (permutation, mode)
            for permutation in ALL
            for mode in ("wear", "steady", "shock")
        ]
        cases.append((None, "shuffled"))
        for order, mode in cases:
            rows, target, onset = episode(p, family, seed, order, mode, ref, answers)
            suffix = (
                ""
                if order is None
                else ("_moved" if order[target] != target else "_fixed")
            )
            key = mode + suffix
            points = summarize(rows, onset, False)
            for method, counts in points.items():
                data[key][method].update(counts)
            if mode == "wear":
                opposite = summarize(rows, onset, True)
                for method, counts in opposite.items():
                    data["shadow" + suffix][method].update(counts)
                bound = paired[suffix[1:]]
                for q, a, y, z, decisions, _, _, i in rows:
                    different = y != z
                    held = decisions["move"][q] == "hold"
                    bound["items"] += 1
                    bound["disagree"] += int(different)
                    bound["one_false_hold"] += int(different and held)
                    bound["one_miss"] += int(different and not held)
                    if different and suffix not in examples:
                        examples[suffix] = {
                            "seed": seed,
                            "permutation": order,
                            "tick": i,
                            "query": q,
                            "visible_line": y,
                            "hidden_line": z,
                            "held": held,
                        }
                    assert not different or ((a == y) + (a == z) == 1)
    tests = {}
    for key, d in data.items():
        assert len({v["candidate_holds"] for v in d.values()}) == 1
        assert {v["episodes"] for v in d.values()} == {
            len(seeds)
            * (1 if key == "shuffled" else 18 if key.endswith("_moved") else 6)
        }
        assert not any(
            v["first_unknown"] or v["unknown"] or v["unanswered"] for v in d.values()
        )
    for c in paired.values():
        assert c["disagree"] == c["one_false_hold"] + c["one_miss"]
    for p1, p2 in zip(
        ("wear_fixed", "wear_moved"), ("shadow_fixed", "shadow_moved"), strict=True
    ):
        for method in ("fixed", "move", "lag"):
            a, b = data[p1][method], data[p2][method]
            assert (a["withheld"], a["candidate_holds"]) == (
                b["withheld"],
                b["candidate_holds"],
            )
    if seeds == FRESH:
        main = data["wear_moved"]
        new = main["move"]
        n = new["with_error"]
        tests = {
            "denominator": n >= 500,
            "hits": 20 * new["hit"] >= 19 * n,
            "increase": 2 * (new["hit"] - main["fixed"]["hit"]) > n,
            "within_query": new["hit"] > new["stratified_hit"],
            "correct_group": 10 * new["right"] >= 9 * n,
            "cost": 10 * new["cost"] <= new["correct"],
        }
    return {
        "data": {k: {m: clean(v) for m, v in d.items()} for k, d in data.items()},
        "paired": dict(paired),
        "examples": examples,
        "tests": tests,
    }


def run(seeds):
    with subprocess.Popen(
        [sys.executable, "-B", __file__, "reader"],
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            results = {}
            for f in FAMILIES:
                results[f] = collect(process, f, seeds)
                print(f, results[f]["tests"], file=sys.stderr, flush=True)
        finally:
            process.stdin.close()
        assert process.wait(timeout=30) == 0
    return json.loads(json.dumps(results))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["dev"], ["held"], ["check"], ["reader"]):
        raise SystemExit("Use trial.py dev | held | check")
    if sys.argv[1] == "reader":
        child()
    else:
        results = run(DEV if sys.argv[1] == "dev" else FRESH)
        if sys.argv[1] == "check":
            assert results == json.loads((HERE / "bindings.json").read_bytes())
            print("All permutations and paired outcomes match")
        else:
            print(json.dumps(results, sort_keys=True, indent=2))
