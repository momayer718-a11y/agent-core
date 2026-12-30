"""Rebuild the branch comparison from a per-tick queue and scalar opportunity counts."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys

from paired import input_day, run, assess

ROOT = Path(__file__).resolve().parent
TESTS = ("copy", "replace", "now")
NAMES = ("actual", "paired", "left", "right")


def durations(step, offers, kind):
    a, b, head, overhead = step
    issue = [a[0] + offers[0], b[0] + offers[1]]
    start = min(issue)
    costs = [None, None]
    line = []
    for t in range(start, start + 10):
        for p in (head, 1 - head):
            if t == issue[p]:
                line.append(p)
        if issue[0] == issue[1] and t < start + overhead:
            continue
        for _ in range(1 if kind == "gate" else 2):
            if line:
                p = line.pop(0)
                job = step[p]
                costs[p] = t - job[0] + job[2]
    assert None not in costs
    return costs


def alternative(before):
    seq = [(sent - arrival, done - sent) for arrival, _, sent, _, done in before[-16:]]
    w = seq[-1][0]
    matched = [lag for move, lag in seq[:-1] if move == w]
    data = [t for _, t in seq]
    if matched:
        data[-1] = matched[-1]
    return (1 - w) if data[-1] > mean([min(data), max(data)]) else w


def day_scores(day, trace, baseline, kind):
    acts = [[j[2] - j[0] for j in row] for row in trace]
    score = {}
    for name in NAMES:
        copied = [row[:] for row in acts]
        for lo in (0, 48):
            for f in (0, 1):
                for g in (0, 1):
                    idx = [
                        n for n in range(lo, lo + 48) if day[n][0][1] == f and day[n][1][1] == g
                    ]
                    shifted = idx[len(idx) // 2 :] + idx[: len(idx) // 2]
                    for old, new in zip(idx, shifted, strict=True):
                        if name in ("left", "paired"):
                            copied[old][0] = acts[new][0]
                        if name in ("right", "paired"):
                            copied[old][1] = acts[new][1]
        full = []
        for row, act in zip(day, copied, strict=True):
            elapsed = durations(row, act, kind)
            pair = []
            for j, cost in enumerate(elapsed):
                arrival, force, work = row[j]
                assert act[j] >= force
                end = arrival + cost
                pair.append([arrival, force, arrival + act[j], end - work, end])
            full.append(pair)
        if name == "actual":
            assert full == trace
        counts, _, _ = assess(baseline, full)
        counts["coincide"] = sum(row[0][2] == row[1][2] for row in full)
        score[name] = counts
    return score


def verify(file):
    data = json.loads((ROOT / file).read_bytes())
    first, last = data["first"], data["last"]
    assert (first, last) in ((541, 548), (64001, 64320))
    assert set(data["devices"]) == set(data["tests"]) == {"gate", "dock"}
    for kind, sheet in data["devices"].items():
        assert set(sheet) == {
            "lasting-aligned",
            "lasting-offset",
            "fresh-aligned",
            "lasting-free",
        }
        for condition, expected in sheet.items():
            budgets = {n: Counter() for n in NAMES}
            results = {cut: Counter() for cut in ("early", "late", "whole")}
            margins = {t: Counter() for t in TESTS}
            selected = {}
            digest = sha256()
            for seed in range(first, last + 1):
                day = input_day(seed, kind, condition)
                rows = run(day, "range", kind, {}, seed, None)
                base = run(day, "now", kind, {}, seed, None)
                days = day_scores(day, rows, base, kind)
                for name, scores in days.items():
                    budgets[name].update(scores)
                history = [[q[s] for q in rows] for s in (0, 1)]
                choices = []
                hits = Counter()
                for n in range(4, 96):
                    initial = [j[2] - j[0] for j in rows[n]]
                    for s in (0, 1):
                        if day[n][s][1]:
                            continue
                        common = initial[:]
                        common[s] = 0
                        early = durations(day[n], common, kind)
                        common[s] = 1
                        late = durations(day[n], common, kind)
                        moves = [
                            initial[s],
                            history[s][n - 1][2] - history[s][n - 1][0],
                            alternative(history[s][:n]),
                            0,
                        ]
                        win = None
                        if early[0] > late[0] and early[1] > late[1]:
                            label, win = "yield", 1
                        elif early[0] < late[0] and early[1] < late[1]:
                            label, win = "go", 0
                        elif early == late:
                            label = "unchanged"
                        elif early[0] == late[0] or early[1] == late[1]:
                            label = "one_changes"
                        else:
                            label = "opposed"
                        choices.append([n + 1, s, moves, [early, late], label, win])
                        card = dict(
                            seed=seed,
                            job=n + 1,
                            side=s,
                            actions=moves,
                            elapsed=[early, late],
                            category=label,
                        )
                        selected.setdefault("first", card)
                        stats = Counter(eligible=1, chosen_wait=initial[s])
                        stats[label] += 1
                        stats["correct"] += int(initial[s] == win)
                        for alt, act in zip(TESTS, moves[1:], strict=True):
                            stats[alt] += int(act == win)
                            stats[alt + "_changed"] += int(act != initial[s])
                            if win is None or act == initial[s]:
                                stats[alt + "_tie"] += 1
                            elif initial[s] == win:
                                stats[alt + "_better"] += 1
                                selected.setdefault(alt + "_fixed", card)
                            else:
                                stats[alt + "_worse"] += 1
                                selected.setdefault(alt + "_broke", card)
                        hits.update(stats)
                        results["early" if n < 48 else "late"].update(stats)
                results["whole"].update(hits)
                for name in TESTS:
                    a, b = hits["correct"], hits[name]
                    margins[name]["tie" if a == b else ("won" if a > b else "lost")] += 1
                digest.update(
                    json.dumps(
                        [seed, days, choices], separators=(",", ":"), sort_keys=True
                    ).encode()
                )
            assert digest.hexdigest() == expected["digest"]
            assert budgets == expected["daily"] and margins == expected["days"]
            for part, tally in results.items():
                assert Counter(expected["counts"][part]) == tally
            assert selected == expected["examples"]
        a = sheet["lasting-aligned"]["counts"]["whole"]
        assert data["tests"][kind] == (a["correct"] > max(a["copy"], a["replace"]))
        print(
            kind,
            first,
            last,
            "branches, ledgers, opportunities and counterexamples agree",
            flush=True,
        )
    assert data["passed"] == all(data["tests"].values())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    for name in sys.argv[1:] or ("forks_dev.json", "forks_hold.json"):
        verify(name)
