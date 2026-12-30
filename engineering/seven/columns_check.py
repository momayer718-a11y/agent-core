"""Independent table projection, tick queue and census for the published schedules."""

import hashlib
import json
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
from random import Random
import sys

RULES = (
    "short",
    "minimal",
    "full",
    "keep",
    "now",
    "forever",
    "next",
    "rotate",
    "offset",
)
SETS = [c for size in range(6) for c in combinations(range(5), size)]
PROJECT = {
    work: {k: tuple(work[i] for i in k) for k in SETS}
    for work in product([2, 4], repeat=5)
}


@lru_cache(maxsize=8192)
def fits(records, style):
    outputs = []
    for c in [SETS[-1]] if style == "full" else SETS:
        if style == "short" and outputs and len(c) > len(outputs[0][0]):
            break
        if any(set(old) < set(c) for old, _ in outputs):
            continue
        groups = {}
        for sample, value in records:
            label = PROJECT[sample][c]
            if groups.setdefault(label, value) != value:
                break
        else:
            outputs.append((c, groups))
    return outputs


def can_skip(history, task, mode="short"):
    if mode == "rotate":
        history = [(a, history[n - 1][1]) for n, (a, _) in enumerate(history)]
        mode = "short"
    choices = fits(frozenset(history), mode)
    return bool(
        choices and all(group.get(PROJECT[task][c], 0) > 4 for c, group in choices)
    )


def enqueue(ready, w, other):
    todo = defaultdict(list)
    todo[ready + w].append(0)
    todo[other].append(1)
    busy = 0
    q = []
    starts = [None, None]
    for clock in range(32):
        if len(todo[clock]) == 2:
            busy = 2
        q.extend(reversed(todo[clock]))
        if not busy and q:
            starts[q.pop(0)] = clock
            busy = 2
        if busy:
            busy -= 1
    l, r = starts
    return [ready, w, ready + w, l, l + 2, other, r, r + 2]


def run(day, cols, mode, copy):
    log = []
    table = []
    minimum = 999
    old = None
    for j, current in enumerate(day):
        previous = log[-1] if j else None
        if mode == "offset":
            wait = copy[j if j < 8 else (55 if j == 8 else j - 1)][1]
        elif mode == "now" or old is None:
            wait = 0
        elif mode == "keep":
            wait = old
        elif mode == "forever":
            wait = 0 if any(t > 2 * old for _, t in table) else old
        elif mode == "next":
            wait = 0 if previous[1] and previous[4] - previous[2] > 4 else old
        else:
            wait = 0 if can_skip(table, current, mode) else old
        # The serial pair always finishes at least as late as every separate job.
        ready = current[cols[0]] + current[cols[1]]
        event = enqueue(ready, wait, 16 if j == 0 else 8)
        value = event[4] - event[2]
        assert value in (2, 6)
        if wait:
            table.append((current, value))
        minimum = min(minimum, value)
        if old is None and value > 2 * minimum:
            old = minimum
        log.append(event)
    return log


def priced(a, b):
    d = {}
    for key, index, limit in [("a", 4, 12), ("b", 7, 2)]:
        jobs = [
            [t[index] - (t[5] if index == 7 else 0) for t in rows] for rows in (a, b)
        ]
        totals = [[sum(vs), max(vs), len([v for v in vs if v > limit])] for vs in jobs]
        for j, part in enumerate(["total", "worst", "late"]):
            d[key + "_" + part] = totals[1][j]
            d[key + "_saved_" + part] = totals[0][j] - totals[1][j]
        d[key + "_slower"] = sum(1 for p, q in zip(*jobs) if p < q)
    d["finish"] = max(b[-1][4::3]) - max(a[-1][4::3])
    d["later"] = int(d["finish"] > 0)
    d["loss"] = int(bool(d["a_slower"] or d["b_slower"]))
    d["joint"] = int(d["a_saved_total"] > 0 and d["b_saved_total"] > 0)
    d["clean"] = int(d["joint"] and not d["loss"] and d["finish"] <= 0)
    return d


def intervention(tasks, log, j):
    indices = [v for v in range(j) if log[v][1]]
    history = [(tasks[v], log[v][4] - log[v][2]) for v in indices]
    task = tasks[j]
    filtered = [r for r in history if r[0] != task]
    choices = fits(frozenset(history), "short")
    assert can_skip(history, task) and not can_skip([], task)
    essential = [
        indices[v] + 1
        for v in range(len(history))
        if not can_skip(history[:v] + history[v + 1 :], task)
    ]
    fast = next((i for i, (_, t) in enumerate(history) if t <= 4), None)
    slow = next(
        i
        for i, (x, t) in enumerate(history)
        if t > 4 and any(PROJECT[x][c] == PROJECT[task][c] for c, _ in choices)
    )
    trade = None
    if fast is not None:
        changed = history.copy()
        changed[fast] = (history[fast][0], history[slow][1])
        changed[slow] = (history[slow][0], history[fast][1])
        trade = 0 if can_skip(changed, task) else 2
    return dict(
        essential=essential,
        empty=2,
        exact_removed=0 if can_skip(filtered, task) else 2,
        swap=trade,
        columns=[[x + 1 for x in c] for c, _ in choices],
        exchange=None if trade is None else [indices[slow] + 1, indices[fast] + 1],
    )


def check(p):
    stored = json.loads(Path(p).read_bytes())
    a, b = stored["first"], stored["last"]
    assert (a, b) in [(901, 912), (81001, 81512)]
    assert len(stored["hashes"]) == b - a + 1
    costs = {m: Counter() for m in RULES}
    totals = Counter()
    found = {}
    for seed in range(a, b + 1):
        rng = Random(seed)
        cols = [(x, y) for x in range(5) for y in range(x + 1, 5)][rng.randrange(10)]
        work = [(4,) * 5] * 8 + [
            tuple(2 + 2 * rng.randrange(2) for _ in range(5)) for _ in range(48)
        ]
        traces = {}
        for m in RULES:
            traces[m] = run(work, cols, m, traces.get("short"))
        raw = json.dumps(
            [cols, work, traces], sort_keys=True, separators=(",", ":")
        ).encode()
        assert hashlib.sha256(raw).hexdigest() == stored["hashes"][seed - a], seed
        held, actual = traces["keep"], traces["short"]
        assert (
            all(r[1] == 2 for r in actual[4:8])
            and priced(traces["now"][4:8], actual[4:8])["clean"]
        )
        for m in RULES:
            costs[m].update(priced(held, traces[m]))
        moves = [i for i in range(8, 56) if actual[i][1] != held[i][1]]
        joint = [i for i in moves if actual[i][0] == 6]
        unseen = [i for i in joint if work[i] not in set(work[:i])]
        errors = [i for i in moves if actual[i][0] == 8]
        solo = [
            i
            for i in joint
            if i < 55 and all(actual[t][:2] == [8, 2] for t in [i - 1, i + 1])
        ]
        positions = {"first": moves, "single": solo, "new": unseen, "error": errors}
        interventions = {
            k: intervention(work, actual, v[0]) for k, v in positions.items() if v
        }
        first = interventions.get("first", {})
        swap = interventions.get("single", {}).get("swap") == 2
        passed = swap and priced(held, actual)["clean"]
        if passed:
            positions["passed"] = solo
        for k, v in positions.items():
            if not v or k in found:
                continue
            j = v[0]
            sample = stored["cases"][k]
            assert (sample["seed"], sample["at"]) == (seed, j + 1)
            assert sample["read"] == list(work[j]) and sample["serial"] == [
                i + 1 for i in cols
            ]
            assert (
                sample["trial"] == actual[j - 1 : j + 2]
                and sample["held"] == held[j - 1 : j + 2]
            )
            rows = [n + 1 for n in range(j) if actual[n][1]]
            assert rows == sample["source_index"]
            assert sample["prior"] == [
                [
                    sum(2**z for z, t in enumerate(work[i - 1]) if t == 4),
                    actual[i - 1][4] - actual[i - 1][2],
                ]
                for i in rows
            ]
            for r, t in intervention(work, actual, j).items():
                assert sample[r] == t
            found[k] = seed
        totals.update(
            days=1,
            eligible=1,
            used=int(bool(moves)),
            no_move=int(not moves),
            singles=len(solo),
            single_days=int(bool(solo)),
            swapped=int(swap),
            empty=int(bool(moves)),
            first_changes_on_one_deletion=int(bool(first.get("essential"))),
            first_still_changes_without_equal=int(first.get("exact_removed") == 0),
            new_days=int(bool(unseen)),
            new=len(unseen),
            harm_days=int(bool(errors)),
            errors=len(errors),
            consecutive=sum(i - 1 in moves for i in moves),
            exception=len(moves),
            no_opportunity=int(all(x[0] != 6 for x in held[8:])),
            passed=int(passed),
        )
        for key, start in (("early", 8), ("later", 32)):
            section = range(start, start + 24)
            for what, arr in [("moves", moves), ("joint", joint), ("harm", errors)]:
                totals[key + "_" + what] += len(set(arr) & set(section))
            totals[key + "_saved"] += sum(
                held[i][k] - actual[i][k] for i in section for k in (4, 7)
            )
    assert set(stored["cases"]) == set(found)
    assert dict(totals) == stored["counts"]
    assert costs == stored["costs"]
    savings = {k: q["a_saved_total"] + q["b_saved_total"] for k, q in costs.items()}
    tests = {m: savings[m] < savings["short"] for m in ("full", "rotate", "offset")}
    tests.update(
        success=totals["passed"] >= (b - a + 1) * 0.75,
        transfer=totals["new_days"] >= (b - a + 1) / 2,
    )
    assert tests == stored["tests"] and all(tests.values()) == stored["passed"]
    print(a, b, "all decisions, exchanges, census and costs verified", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit("Supply one or more result files")
    for path in sys.argv[1:]:
        check(path)
