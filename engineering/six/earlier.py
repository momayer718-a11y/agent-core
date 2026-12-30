"""Local choices in paired arrival calendars. No signal from the scoring code."""

import argparse
import json
import random
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = {"dev": (701, 708), "hold": (71001, 71512)}
POLICIES = ("both", "keep", "gap", "fast", "now")
ENV = {"normal": 1, "absent": 0, "frequent": 4}


def calendar(seed, threshold):
    rng = random.Random(seed)
    split = 18 + rng.getrandbits(3)
    early = [rng.getrandbits(4) < threshold for _ in range(48)]
    order = [rng.getrandbits(1) for _ in early]
    return split, early, order


def decide(memory, policy):
    # One tuple per completed item (own interval, voluntary wait, post-send time).
    if not memory or policy == "now":
        return 0
    m = min(r[2] for r in memory)
    gap, wait, lag = memory[-1]
    if lag > 2 * m:
        return m
    short = len(memory) >= 7 and gap < sorted(r[0] for r in memory[-6:-1])[2]
    trigger = {
        "both": short and lag == m,
        "fast": lag == m,
        "gap": short,
        "keep": False,
    }
    return 0 if wait and trigger[policy] else wait


def process(arrivals, waits, priority):
    sent = [a + w for a, w in zip(arrivals, waits, strict=True)]
    first = priority if sent[0] == sent[1] else int(sent[0] > sent[1])
    start = sent[first] + 2 * (sent[0] == sent[1])
    begins = [0, 0]
    begins[first] = start
    begins[1 - first] = max(start + 2, sent[1 - first])
    return [
        [arrivals[i], waits[i], sent[i], begins[i], begins[i] + 2] for i in range(2)
    ]


def play(data, shifted, policy, mirror=False):
    split, early, order = data
    memories = [[], []]
    previous = [None, None]
    rows = []
    for i, q in enumerate(early):
        at = 12 * (i + 1)
        arrivals = [at - q, at + 5 * int(i < 6 or (shifted and i >= split))]
        if mirror:
            arrivals.reverse()
        assert not rows or max(r[4] for r in rows[-1]) <= min(arrivals)
        waits = [decide(mem, policy) for mem in memories]
        pair = process(arrivals, waits, order[i] ^ int(mirror))
        for k, (a, w, s, _, f) in enumerate(pair):
            gap = None if previous[k] is None else a - previous[k]
            memories[k].append((gap, w, f - s))
            previous[k] = a
        rows.append(pair)
    return rows


def metrics(log):
    out = []
    for s in range(2):
        spans = [r[s][4] - r[s][0] for r in log]
        out.append([sum(spans), max(spans), sum(v > 4 for v in spans)])
    return out


def compare(base, trial):
    orig = metrics(base)
    new = metrics(trial)
    slower = [
        sum(
            y[s][4] - y[s][0] > x[s][4] - x[s][0]
            for x, y in zip(base, trial, strict=True)
        )
        for s in (0, 1)
    ]

    def end(x):
        return max(t[4] for t in x[-1])

    m = {
        "days": 1,
        "end_change": end(trial) - end(base),
        "later_end": int(end(trial) > end(base)),
    }
    for k, name in enumerate("ab"):
        for j, label in enumerate(["time", "worst", "late"]):
            m[name + "_" + label] = new[k][j]
            m[name + "_saved_" + label] = orig[k][j] - new[k][j]
        m[name + "_slower"] = slower[k]
    m["joint"] = int(
        all(
            m[k + "_saved_time"] > 0
            and m[k + "_saved_worst"] >= 0
            and m[k + "_saved_late"] >= 0
            for k in "ab"
        )
    )
    m["harmed"] = int(
        any(m[k + "_saved_" + f] < 0 for k in "ab" for f in ("time", "worst", "late"))
    )
    m["clean_joint"] = int(m["joint"] and not any(slower))
    return m


def memory_at(log, index, side=0):
    data = []
    prev = None
    for row in log[: index + 1]:
        a, w, s, _, f = row[side]
        data.append((None if prev is None else a - prev, w, f - s))
        prev = a
    return data


def diagnosis(data, pair, reference, eligible, policy):
    split, early, order = data
    stable, moved = pair
    notes = {"eligible": int(eligible)}
    if not eligible:
        return notes
    habitual = [row[0][1] > 0 for row in stable[split:]]
    notes["false_stop"] = int(not all(habitual))
    notes["both_waiting_at_start"] = int(
        stable[split][0][1] > 0 and moved[split][0][1] > 0
    )
    notes["stop_in_moved"] = int(any(row[0][1] == 0 for row in moved[split:]))
    first = next(
        (
            i
            for i in range(split, len(early))
            if early[i] and stable[i][0][1] and moved[i][0][1]
        ),
        None,
    )
    if first is None:
        return dict(
            notes, reason="no_waited_early" if any(early[split:]) else "no_early"
        )
    i = first
    notes["at"] = i + 1
    earlier = memory_at(stable, i)
    later = memory_at(moved, i)
    old = stable[i]
    actual = moved[i]

    def natural_cost(x):
        baseline = process([x[0][0] + 1, x[1][0]], [item[1] for item in x], order[i])
        return [a[4] - a[0] - (b[4] - b[0]) for a, b in zip(x, baseline, strict=True)]

    notes["physical"] = [natural_cost(old), natural_cost(actual)]
    notes["only_return_differs"] = int(
        earlier[:-1] == later[:-1]
        and earlier[-1][:2] == later[-1][:2]
        and earlier[-1][2] != later[-1][2]
    )
    if i == len(early) - 1:
        return dict(notes, reason="last_only")
    acts = [log[i + 1][0][1] for log in pair]
    assert acts == [decide(mem, policy) for mem in (earlier, later)]
    exchanged = []
    for own, other in [(earlier, later), (later, earlier)]:
        exchanged.append(decide(own[:-1] + [(*own[-1][:2], other[-1][2])], policy))
    erased = [old[0][1], actual[0][1]]
    unchanged = all(
        log[: i + 1] == ref[: i + 1] for log, ref in zip(pair, reference, strict=True)
    )
    cmp = compare(reference[1], moved)
    safe = (
        cmp["a_saved_time"] > 0
        and cmp["b_saved_time"] >= 0
        and not cmp["harmed"]
        and cmp["a_slower"] == cmp["b_slower"] == 0
    )
    flags = [
        ("already_different", unchanged),
        ("no_signal", notes["only_return_differs"]),
        ("no_immediate_split", acts[0] > 0 and acts[1] == 0),
        ("no_exchange", exchanged == acts[::-1] and erased[0] == erased[1]),
        ("stopped_while_needed", all(habitual) and stable == reference[0]),
        ("waited_again", all(row[0][1] == 0 for row in moved[i + 1 :])),
        ("not_safe", safe),
    ]
    notes.update(
        acts=acts,
        swapped=exchanged,
        masked=erased,
        return_times=[earlier[-1][2], later[-1][2]],
        compared=cmp,
    )
    return dict(notes, reason=next((code for code, ok in flags if not ok), "passed"))


def run(start, end, threshold, sim=play, schedule=calendar):
    summary = {}
    examples = {}
    hashes = sha256()
    counters = {p: Counter() for p in POLICIES}
    all_views = {}
    for seed in range(start, end + 1):
        data = schedule(seed, threshold)
        split = data[0]
        paths = {p: [sim(data, m, p) for m in (False, True)] for p in POLICIES}
        reference = paths["keep"]
        baseline = paths["now"]
        prefix = reference[0][split - 4 : split]
        old_gain = compare(baseline[0][split - 4 : split], prefix)
        eligible = bool(
            old_gain["joint"] and all(r[0][1] and not r[1][1] for r in prefix)
        )
        for policy, pair in paths.items():
            counter = counters[policy]
            assert pair[0][:split] == pair[1][:split]
            for j, log in enumerate(pair):
                assert all(
                    a == b[::-1]
                    for a, b in zip(log, sim(data, bool(j), policy, True), strict=True)
                )
                for label, control in [("keep", reference), ("now", baseline)]:
                    key = ("shift" if j else "stay") + "_" + policy + "_vs_" + label
                    summary.setdefault(key, Counter()).update(compare(control[j], log))
                # The controller never receives the world, seed, label, or peer information.
                for k in (0, 1):
                    visited = {}
                    for idx, r in enumerate(log):
                        a, wait, send, begin, finish = r[k]
                        assert send == a + wait <= begin and finish == begin + 2
                        if idx < 2:
                            assert wait == 0
                        tag = (policy, tuple(visited.values()))
                        assert all_views.setdefault(tag, wait) == wait
                        visited[idx] = (
                            None if not idx else a - log[idx - 1][k][0],
                            wait,
                            finish - send,
                        )
            obs = diagnosis(data, pair, reference, eligible, policy)
            hashes.update(
                json.dumps([seed, policy, pair, obs], separators=(",", ":")).encode()
            )
            counter["days"] += 1
            counter["eligible"] += int(eligible)
            counter["pre_joint"] += old_gain["joint"]
            counter["ineligible"] += int(not eligible)
            if eligible:
                reason = obs["reason"]
                counter[reason] += 1
                for key in (
                    "false_stop",
                    "stop_in_moved",
                    "both_waiting_at_start",
                    "only_return_differs",
                ):
                    counter[key] += obs.get(key, 0)
                if "physical" in obs:
                    counter["waited_early"] += 1
                    for env, delta in zip(
                        ("stay", "shift"), obs["physical"], strict=True
                    ):
                        counter[env + "_early_hurt"] += int(max(delta) > 0)
                        for side, n in zip("ab", delta, strict=True):
                            counter[env + "_" + side + "_cost"] += n
                    counter["free_pass"] += int(
                        reason == "passed" and max(map(max, obs["physical"])) <= 0
                    )
                if policy == "both" and reason not in examples:
                    i = obs.get("at", split + 1) - 1
                    examples[reason] = {
                        "seed": seed,
                        "shift": split + 1,
                        "diagnosis": obs,
                        "stay": pair[0][i : i + 2],
                        "shifted": pair[1][i : i + 2],
                        "costs": [
                            metrics(t)
                            for t in (
                                baseline[0],
                                reference[0],
                                pair[0],
                                baseline[1],
                                reference[1],
                                pair[1],
                            )
                        ],
                    }
        all_views.clear()
    outcomes = [
        "no_early",
        "no_waited_early",
        "last_only",
        "already_different",
        "no_signal",
        "no_immediate_split",
        "no_exchange",
        "stopped_while_needed",
        "waited_again",
        "not_safe",
        "passed",
    ]
    for counter in counters.values():
        assert sum(counter[k] for k in outcomes) == counter["eligible"]
        for k in outcomes + [
            "free_pass",
            "waited_early",
            "false_stop",
            "stay_early_hurt",
            "shift_early_hurt",
        ]:
            counter.setdefault(k, 0)
    c = counters["both"]
    n = end - start + 1
    passed = bool(
        3 * c["eligible"] >= n
        and 2 * c["passed"] >= c["eligible"]
        and 5 * c["passed"] >= n
        and c["false_stop"] == 0
        and c["passed"] > max(counters[k]["passed"] for k in ("fast", "gap"))
    )
    return {
        "digest": hashes.hexdigest(),
        "counts": counters,
        "comparisons": summary,
        "examples": examples,
        "passed": passed,
    }


def collect(name, sim=play, schedule=calendar):
    first, last = SIZES[name]
    trials = {k: run(first, last, t, sim, schedule) for k, t in ENV.items()}
    return {
        "first": first,
        "last": last,
        "trials": trials,
        "passed": trials["normal"]["passed"],
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", choices=SIZES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = collect(args.sample)
    if args.check:
        assert result == json.loads((HERE / f"earlier_{args.sample}.json").read_bytes())
        print("All paired arrivals, choices, controls and outcomes agree.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
