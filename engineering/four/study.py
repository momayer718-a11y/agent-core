"""Freeze the prediction from a prefix before building any later offers."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from worlds import (
    CUT,
    DEV,
    DEVICES,
    HELD,
    MODES,
    after,
    first,
    grade,
    lines,
    observe,
    past,
)

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/trace.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.trace import trace  # noqa: E402


@dataclass(frozen=True)
class Reply:
    state: str
    options: tuple[int, ...]
    pick: int | None


def intervals(old):
    result = []
    for times in old.free:
        gap = [y - x for x, y in zip(sorted(old.take), sorted(times), strict=True)]
        assert min(gap) >= 0
        result.append((min(gap), max(gap)))
    return tuple(result)


def material(sight, limits, names=("L", "R"), reverse=False):
    """IDs are serial within each sensor, with no cross-stream join keys."""
    windows = {name: list(bounds) for name, bounds in zip(names, limits, strict=True)}
    events = [
        dict(op="take", id=f"t{i}", tick=t, seen=t) for i, t in enumerate(sight.take)
    ]
    for s in (1, 0) if reverse else (0, 1):
        name = names[s]
        lag = CUT - 1 - sight.through[s]
        for i, t in enumerate(sight.free[s]):
            events.append(
                dict(op="release", id=f"u{name}-{i}", source=name, tick=t, seen=t + lag)
            )
    # Sort only by arrival time. Put range declarations after all returns.
    events.sort(key=lambda row: row["seen"])
    for s, name in enumerate(names):
        events.append(
            dict(
                op="seal",
                id="end" + name,
                source=name,
                tick=sight.through[s],
                seen=CUT - 1,
            )
        )
    events.append(dict(op="close", id="receipt", tick=CUT - 1, seen=CUT - 1))
    if reverse:
        for i, row in enumerate(events):
            row["id"] = f"ev{999 - i}"
    return dict(windows=windows, events=events)


def read(sight, limits, names=("L", "R"), reverse=False):
    result = trace(material(sight, limits, names, reverse), CUT)
    assert not result["execution_authorized"] and not result["causal_proof"]
    fixed = result["fixed"]
    choices = tuple(sorted(names.index(k) for k in fixed["sources"]))
    return Reply(
        fixed["state"], choices, choices[0] if fixed["state"] == "unique" else None
    )


def first_difference(x, y):
    a, b = Counter(x), Counter(y)
    return min((t for t in set(a) | set(b) if a[t] != b[t]), default=None)


def half(sizes, truth):
    return 1 + (sizes[truth] > sizes[1 - truth]) - (sizes[truth] < sizes[1 - truth])


def commit(kind, seed):
    """Make every decision for this opening without any later orders or outcome."""
    limits = intervals(past(kind, seed))
    rows, gate = first(seed)
    decisions = {}
    for mode in MODES:
        for pos in range(2):
            logs = lines(kind, rows, mode, pos, gate)
            for meter in range(2):
                sight = observe(logs, meter, mode, pos, gate)
                reply = read(sight, limits)
                renamed = read(sight, limits, ("z", "aa"), True)
                assert renamed == reply
                if mode in ("shadow", "quiet"):
                    assert decisions["gate", pos, meter][:2] == (sight, reply)
                decisions[mode, pos, meter] = (sight, reply, logs)
    return decisions


def one(kind, seed, decisions):
    """Scoring only. Yield one row per paired condition."""
    rows, gate = first(seed)
    normal, quiet = rows + after(seed), rows + after(seed, quiet=True)
    for (mode, pos, meter), (seen, answer, prefix) in decisions.items():
        work = quiet if mode == "quiet" else normal
        logs = lines(kind, work, mode, pos, gate)
        actual, errors = grade(kind, work, mode, pos, gate, logs, meter)
        assert seen == observe(logs, meter, mode, pos, gate)
        assert logs[actual].take[: len(rows)] == prefix[actual].take
        twin, reverse, _ = decisions[mode, pos, 1 - meter]
        measures = Counter(runs=1, orders=len(work), renamed=1, interventions=2)
        measures["state_" + answer.state] += 1
        measures["fixed_" + str(len(answer.options))] += 1
        gap = first_difference(*seen.free)
        split = first_difference(*(log.take for log in prefix))
        hit = any(
            t > appointment
            for log in prefix
            for (appointment, _), t in zip(rows, log.take, strict=True)
        )
        if hit:
            measures["gate_hit"] += 1
        if seen == twin:
            assert answer == reverse
            measures["same_sight"] += 1
        if answer.pick is not None and reverse.pick is not None:
            measures["both_answer"] += 1
            measures["flip" if reverse.pick != answer.pick else "unchanged"] += 1
        if split is not None:
            measures["physical_split"] += 1
        if gap is not None:
            measures["dial_split"] += 1
        t = errors[0] if errors else None
        measures["old_wrong"] += len(errors)
        early = t is not None and t <= CUT
        if t is None:
            measures["clean"] += 1
        else:
            measures["failure"] += 1
            if early:
                measures["too_early"] += 1
        chosen = answer.pick is not None
        later_wrong = sum(x > CUT for x in errors)
        if chosen:
            measures["chosen"] += 1
            measures["right" if answer.pick == actual else "wrong"] += 1
            measures["pause_good"] += 22 - later_wrong
            measures["pause_bad"] += later_wrong
            if early:
                measures["after_first"] += 1
            elif t is None:
                measures["quiet_answer"] += 1
            else:
                measures["before_first"] += 1
                measures["in_time" if answer.pick == actual else "misled"] += 1
                measures["last_x2"] += half(
                    [max(seq, default=-1) for seq in seen.free], actual
                )
                measures["busy_x2"] += half(list(map(len, seen.free)), actual)
                measures["random_x2"] += 1
        elif errors:
            measures["no_answer_on_failure"] += 1
        measures["unprevented"] += len(errors) - (later_wrong if chosen else 0)
        times = {
            "T": t,
            "first_take_split": split,
            "first_dial_split": gap,
            "read_at": CUT if chosen else None,
            "lead": t - CUT if t and chosen and t > CUT else None,
        }
        yield mode, pos, meter, measures, times, answer, actual


def evaluate(seeds):
    output = {}
    for kind in DEVICES:
        counts = {mode: Counter() for mode in MODES}
        hist = {mode: {} for mode in MODES}
        digests = {mode: hashlib.sha256() for mode in MODES}
        learned = Counter()
        for seed in seeds:
            learned[str(intervals(past(kind, seed))[0])] += 1
            frozen = commit(kind, seed)
            for mode, p, m, row, times, answer, actual in one(kind, seed, frozen):
                counts[mode].update(row)
                for name, tick in times.items():
                    if tick is not None:
                        hist[mode].setdefault(name, Counter())[str(tick)] += 1
                payload = [
                    seed,
                    p,
                    m,
                    times,
                    answer.state,
                    answer.options,
                    answer.pick,
                    actual,
                    dict(row),
                ]
                digests[mode].update(
                    (json.dumps(payload, sort_keys=True) + "\n").encode()
                )
        table = {}
        for mode, c in counts.items():
            assert c["failure"] + c["clean"] == c["runs"] == len(seeds) * 4
            assert (
                c["chosen"]
                == c["right"] + c["wrong"]
                == c["before_first"] + c["after_first"] + c["quiet_answer"]
            )
            assert c["in_time"] + c["misled"] == c["before_first"]
            assert (
                c["failure"]
                == c["before_first"] + c["after_first"] + c["no_answer_on_failure"]
            )
            assert c["old_wrong"] == c["unprevented"] + c["pause_bad"]
            assert c["pause_good"] + c["pause_bad"] == 22 * c["chosen"]
            assert c["same_sight"] % 2 == 0
            c["forced_errors_at_least"] = c["same_sight"] // 2
            table[mode] = dict(
                counts=dict(c),
                histograms=hist[mode],
                rows_digest=digests[mode].hexdigest(),
            )
        main = counts["gate"]
        gates = {
            "first_error_majority": 2 * main["failure"] > main["runs"],
            "coverage": 10 * main["in_time"] >= main["failure"] > 0,
            "precision": 100 * main["in_time"] >= 95 * main["before_first"] > 0,
            "advantage": 100 * main["in_time"] >= 70 * main["before_first"] > 0,
            "symmetry": counts["steady"]["chosen"] == counts["both"]["chosen"] == 0,
        }
        output[kind] = dict(
            windows=learned, checks=gates, passed=all(gates.values()), modes=table
        )
    return {
        "seeds": [min(seeds), max(seeds)],
        "devices": output,
        "joint": all(r["passed"] for r in output.values()),
    }


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dev", "held", "check"))
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("assertions required")
    if args.mode == "check":
        for cases, file in ((DEV, "dev.json"), (HELD, "counts.json")):
            assert evaluate(cases) == json.loads((HERE / file).read_bytes())
        print("All paired conditions, masks, checks, timing and replay digests match")
    else:
        print(
            json.dumps(
                evaluate(DEV if args.mode == "dev" else HELD), sort_keys=True, indent=2
            )
        )


if __name__ == "__main__":
    run()
