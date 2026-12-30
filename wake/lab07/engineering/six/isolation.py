"""Replay each distinct local input once per rule in a fresh interpreter.

The parent expands the frozen action masks and handles all receipt interventions.
Only (wait length, relative rows) goes to the rule. No scene keys or labels
are passed. This checks data sufficiency, not adversarial process isolation.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys

from reference import clocks, delivered, demand, listing, original, read_group, scenes


WORKER = """
import json
import sys
sys.path.insert(0, '.')
from observer import habit
from respond import calendar, speed
from rules import cautious, relaxed
choose = dict(keep=habit, calendar=calendar, speed=speed, cautious=cautious, relaxed=relaxed)[sys.argv[1]]
for w, rows in json.load(sys.stdin):
    action = choose(w, tuple(map(tuple, rows)))
    if type(action) is not int or action not in (0, w):
        raise ValueError('action')
    print(action)
"""


def challenge(rule, evidence):
    # Reverse lexical order is independent of calendar and intervention order.
    packed = sorted(((json.dumps(v, separators=(",", ":")), y) for v, y in evidence.items()),
                    reverse=True)
    contents = "[" + ",".join(v for v, _ in packed) + "]"
    run = subprocess.run([sys.executable, "-IBS", "-c", WORKER, rule],
                         input=contents, text=True, capture_output=True, check=True,
                         cwd=Path(__file__).resolve().parent)
    demand(not run.stderr, "unexpected output")
    answers = [int(i) for i in run.stdout.splitlines()]
    demand(answers == [y for _, y in packed], (rule, "different decisions"))
    return len(answers)


def examples(held):
    inputs = [read_group("checked", True)] if held else [
        read_group("trial", False), read_group("step", False)]
    for key, *records in zip(scenes(held), *inputs, strict=True):
        s, p = key[10], key[5]
        changes = {"actual": None, "hide": (p, None)}
        if key[8] in (0, 1):
            twin = listing(key, shift=1-key[8])
            changes["swap"] = (p, clocks(twin, original(twin))[s][p][3:])
        options = {"keep_actual": original(key)}
        for row in records:
            demand(tuple(row["scene"]) == key, "ledger key")
            for name, arm in row["arms"].items():
                demand(name not in options, "duplicate rule")
                options[name] = tuple(arm[:2])
        cache = {}
        for name, mask in options.items():
            rule, mode = name.split("_")
            for seat in (0, 1):
                variant = mode if s == seat else "actual"
                index = (mask, seat, variant)
                if index not in cache:
                    stream = clocks(key, mask)[seat]
                    cache[index] = [
                        ((key[2], tuple(map(tuple, delivered(stream, q, changes[variant])))), row[1])
                        for q, row in enumerate(stream)]
                yield rule, cache[index]


def isolate():
    expected = defaultdict(dict)
    summary = {}
    for held, label in ((False, "development"), (True, "held")):
        calls = Counter()
        for rule, batch in examples(held):
            calls[rule] += len(batch)
            seen = expected[rule]
            for view, action in batch:
                demand(seen.setdefault(view, action) == action, "same input, inconsistent action")
        demand(sum(calls.values()) == (1410048 if held else 21120), "coverage")
        summary[label] = calls
    clocks.cache_clear()
    summary["distinct_inputs_by_rule"] = {name: challenge(name, views)
                                           for name, views in sorted(expected.items())}
    return summary


if __name__ == "__main__":
    print(json.dumps(isolate(), indent=2, sort_keys=True))
