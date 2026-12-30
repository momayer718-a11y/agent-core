"""Learn which local times to pool. No target signal or timetable enters select()."""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random
import argparse
import json

HERE = Path(__file__).resolve().parent
RANGES = {"dev": (901, 912), "hold": (81001, 81512)}
METHODS = (
    "keep",
    "now",
    "short",
    "full",
    "minimal",
    "next",
    "forever",
    "rotate",
    "offset",
)
PAIRS = list(combinations(range(5), 2))
MASKS = sorted(range(32), key=lambda m: (m.bit_count(), m))


def schedule(seed):
    rng = Random(seed)
    ij = rng.choice(PAIRS)
    data = [[4] * 5 for _ in range(8)]
    data.extend([[rng.choice((2, 4)) for _ in range(5)] for _ in range(48)])
    return ij, data


def code(values):
    return sum((x == 4) << j for j, x in enumerate(values))


@lru_cache(maxsize=8192)
def masks(fast, slow):
    bad = {x ^ y for x in fast for y in slow}
    if 0 in bad:
        return ()
    result = []
    for m in MASKS:
        if not any(r & m == r for r in result) and all(m & u for u in bad):
            result.append(m)
    return tuple(result)


def split(book, floor, rule):
    fast = frozenset(x for x, v in book if v <= 2 * floor)
    slow = frozenset(x for x, v in book if v > 2 * floor)
    if rule == "full":
        selected = (31,) if fast.isdisjoint(slow) else ()
    else:
        selected = masks(fast, slow)
        if rule != "minimal":
            selected = tuple(
                m for m in selected if m.bit_count() == selected[0].bit_count()
            )
    return selected, slow


def select(x, book, w, rule):
    # w is the learned shortest duration. book contains only the habitual action.
    if not book or rule == "keep":
        return w
    if rule == "forever":
        return 0 if any(t > 2 * w for _, t in book) else w
    if rule == "rotate":
        book = [(u, book[i - 1][1]) for i, (u, _) in enumerate(book)]
    selected, slow = split(book, w, rule)
    if selected and all(any((x ^ u) & m == 0 for u in slow) for m in selected):
        return 0
    return w


def machine(a, w, b):
    x = a + w
    if x < b:
        first = x
        second = max(b, x + 2)
    else:
        second = b + 2 * (b == x)
        first = max(x, second + 2)
    return [a, w, x, first, first + 2, b, second, second + 2]


def play(ij, tasks, rule, forced=None):
    history = []
    floor = None
    habit = None
    trace = []
    previous_slow = False
    for j, values in enumerate(tasks):
        x = code(values)
        a = max(sum(values[i] for i in ij), max(values))
        if forced is not None:
            w = forced[j]
        elif rule == "now" or habit is None:
            w = 0
        elif rule == "next":
            w = 0 if previous_slow else habit
        else:
            w = select(x, history, habit, rule)
        row = machine(a, w, 8 if j else 16)
        duration = row[4] - row[2]
        previous_slow = bool(w and duration > 2 * habit)
        if w:
            history.append((x, duration))
        floor = duration if floor is None else min(floor, duration)
        if habit is None and duration > 2 * floor:
            habit = floor
        trace.append(row)
    return trace


def bill(base, rows):
    out = {}
    for x, side, deadline in [(4, "a", 12), (7, "b", 2)]:
        before, after = (
            [r[x] - (0 if x == 4 else r[5]) for r in group] for group in (base, rows)
        )
        for label, metric in (
            ("total", sum),
            ("worst", max),
            ("late", lambda t: sum(v > deadline for v in t)),
        ):
            out[side + "_" + label] = metric(after)
            out[side + "_saved_" + label] = metric(before) - metric(after)
        out[side + "_slower"] = sum(b > v for v, b in zip(before, after, strict=True))
    out["finish"] = max(rows[-1][4], rows[-1][7]) - max(base[-1][4], base[-1][7])
    out["later"] = int(out["finish"] > 0)
    out["loss"] = int(out["a_slower"] + out["b_slower"] > 0)
    out["joint"] = int(min(out["a_saved_total"], out["b_saved_total"]) > 0)
    out["clean"] = int(out["joint"] and not out["loss"] and not out["later"])
    return out


def story(values, prior, j):
    return [(code(values[h]), r[4] - r[2]) for h, r in enumerate(prior[:j]) if r[1]]


def detail(seed, ij, tasks, trace, keep, j):
    prior = story(tasks, trace, j)
    x = code(tasks[j])
    w = keep[j][1]
    used, slow = split(prior, w, "short")
    early = next(
        (
            i
            for i, (u, v) in enumerate(prior)
            if u in slow and any((u ^ x) & m == 0 for m in used)
        ),
        None,
    )
    quick = next((i for i, (_, v) in enumerate(prior) if v <= 2 * w), None)
    swap = None
    if early is not None and quick is not None:
        edited = prior.copy()
        for a, b in [(early, quick), (quick, early)]:
            edited[a] = (prior[a][0], prior[b][1])
        swap = select(x, edited, w, "short")
    erased = [
        i
        for i in range(len(prior))
        if select(x, prior[:i] + prior[i + 1 :], w, "short")
    ]
    idx = [h + 1 for h, r in enumerate(trace[:j]) if r[1]]
    return dict(
        seed=seed,
        serial=[n + 1 for n in ij],
        at=j + 1,
        read=tasks[j],
        prior=prior,
        source_index=idx,
        columns=[[i + 1 for i in range(5) if m >> i & 1] for m in used],
        swap=swap,
        exchange=None if swap is None else [idx[early], idx[quick]],
        empty=select(x, [], w, "short"),
        exact_removed=select(x, [(u, t) for u, t in prior if u != x], w, "short"),
        essential=[idx[i] for i in erased],
        trial=trace[j - 1 : j + 2],
        held=keep[j - 1 : j + 2],
    )


def day(seed):
    ij, tasks = schedule(seed)
    traces = {m: play(ij, tasks, m) for m in METHODS[:-1]}
    base, run = traces["keep"], traces["short"]
    acts = [r[1] for r in run]
    traces["offset"] = play(ij, tasks, "offset", acts[:8] + acts[-1:] + acts[8:-1])
    checks = bill(traces["now"][4:8], run[4:8])
    eligible = int(checks["clean"] and all(acts[4:8]))
    expenses = {k: bill(base, rows) for k, rows in traces.items()}
    different = [j for j in range(8, len(tasks)) if not acts[j]]
    nice = [j for j in different if run[j][4] < base[j][4] and run[j][7] < base[j][7]]
    fresh = [j for j in nice if tasks[j] not in tasks[:j]]
    loss = [j for j in different if run[j][4] > base[j][4] or run[j][7] > base[j][7]]
    lonely = [
        j
        for j in nice
        if j + 1 < len(tasks)
        and all(acts[t] and run[t][0] == run[t][5] for t in (j - 1, j + 1))
    ]
    details = {}
    for k, l in [
        ("first", different),
        ("new", fresh),
        ("single", lonely),
        ("error", loss),
    ]:
        if l:
            details[k] = detail(seed, ij, tasks, run, base, l[0])
    single = details.get("single")
    first = details.get("first")
    swapped = int(bool(single and single["swap"] == 2))
    clean = int(bool(first and first["empty"] == 2))
    rows = dict(
        days=1,
        eligible=eligible,
        used=int(bool(first)),
        no_move=int(not first),
        singles=len(lonely),
        single_days=int(bool(lonely)),
        swapped=swapped,
        empty=clean,
        first_changes_on_one_deletion=int(bool(first and first["essential"])),
        first_still_changes_without_equal=int(
            bool(first and not first["exact_removed"])
        ),
        new_days=int(bool(fresh)),
        new=len(fresh),
        harm_days=int(bool(loss)),
        errors=len(loss),
        consecutive=sum(not acts[j - 1] for j in different),
        exception=len(different),
        no_opportunity=int(not any(v[0] == 6 for v in run[8:])),
        passed=eligible * swapped * clean * expenses["short"]["clean"],
    )
    for name, left, right in [("early", 8, 32), ("later", 32, 56)]:
        for k, l in [("moves", different), ("joint", nice), ("harm", loss)]:
            rows[name + "_" + k] = sum(left <= j < right for j in l)
        n = bill(base[left:right], run[left:right])
        rows[name + "_saved"] = n["a_saved_total"] + n["b_saved_total"]
    digest = sha256(
        json.dumps([ij, tasks, traces], separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    return rows, expenses, details, digest


def collect(phase):
    a, b = RANGES[phase]
    counts = Counter()
    costs = {m: Counter() for m in METHODS}
    cases = {}
    hashes = []
    for seed in range(a, b + 1):
        rows, ex, details, value = day(seed)
        counts.update(rows)
        hashes.append(value)
        for k, s in ex.items():
            costs[k].update(s)
        for k, v in details.items():
            cases.setdefault(k, v)
        if rows["passed"]:
            cases.setdefault("passed", details["single"])

    def savings(m):
        return costs[m]["a_saved_total"] + costs[m]["b_saved_total"]

    tests = {k: savings("short") > savings(k) for k in ("full", "rotate", "offset")}
    tests.update(
        success=counts["passed"] * 4 >= 3 * counts["days"],
        transfer=counts["new_days"] * 2 >= counts["days"],
    )
    return dict(
        first=a,
        last=b,
        passed=all(tests.values()),
        counts=counts,
        costs=costs,
        tests=tests,
        cases=cases,
        hashes=hashes,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=RANGES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    answer = collect(args.phase)
    if args.check:
        assert answer == json.loads((HERE / f"columns_{args.phase}.json").read_bytes())
        print("Column choices and costs agree.")
    else:
        print(json.dumps(answer, indent=2, sort_keys=True))
