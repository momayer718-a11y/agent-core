"""Separate verification by discrete clocks, ordinal comparisons and queues.

Uses the independent timing reference from the first replication. Does not import
the decision programs, the product or the event-driven device implementations.
"""

import argparse
import hashlib
import json
from collections import Counter, deque
from pathlib import Path

from control import inputs, r, ticks

ROOT = Path(__file__).resolve().parent


def early(uses, returned, least):
    # The k-th receipt cannot precede the earliest possible k-th release.
    return next(
        (t for k, t in enumerate(returned) if k >= len(uses) or t < uses[k] + least),
        None,
    )


def earliest_bound(uses, returned, lo, hi, end):
    for extra in range(9):
        available = iter(returned)
        for use in uses:
            if use + hi + extra > end:
                # All subsequent intervals are likewise unsealed.
                return extra
            item = next((v for v in available if v >= use + lo), None)
            if item is None or item > use + hi + extra:
                break
        else:
            return extra
    return None


def decide(uses, free, lo, hi, ends):
    flags = tuple(early(uses, items, lo) for items in free)
    pick = 1 - int(flags[0] is None) if flags.count(None) == 1 else None
    mins = tuple(
        earliest_bound(uses, items, lo, hi, last)
        for items, last in zip(free, ends, strict=True)
    )
    compatible = [i for i in range(2) if mins[i] == 0]
    possible = [i for i in range(2) if mins[i] is not None]
    new = min((v for v in mins if v), default=None)
    original = (
        compatible[0] if len(compatible) == 1 and min(ends) >= uses[-1] + hi else None
    )
    enough = min(ends) >= uses[-1] + hi + 8
    state = (
        "conflict"
        if not possible
        else "incomplete"
        if not enough
        else "multiple"
        if len(possible) == 2
        else "unique"
    )
    protected = original if state == "unique" else None
    return pick, flags, (original, protected, mins, state, new)


def open_shift(kind, seed, mode, pos, meter):
    training, day, wide, passer = inputs(seed)
    if mode == "quiet":
        day = wide
    historical, returned = ticks(training, (), kind)
    gaps = [t - u for t, u in zip(returned, historical, strict=True)]
    lo, hi = min(gaps), max(gaps)
    gates = [(), ()]
    if mode == "both":
        gates = [passer, passer]
    elif mode not in ("steady", "decoy"):
        gates[pos] = passer
    work = [ticks(day, g, kind) for g in gates]
    outgoing = [list(seq) for seq, events in work]
    if mode == "exit":
        outgoing = [
            [passer[-1] + 1 if t in passer else t for t in seq] for seq in outgoing
        ]
    uses = [t for t in outgoing[meter] if t < 180]
    ends = [179, 179]
    if mode == "late":
        ends[pos] = 115
    free = [[t for t in work[i][1] if t <= ends[i]] for i in range(2)]
    if mode == "decoy":
        free[pos] = [passer[-1] + 1 if t in passer else t for t in free[pos]]
    if mode == "extra":
        lane = r(seed, "local-signal").randint(0, 1)
        free[lane].append(r(seed, "local-time").randint(0, 173))
        free[lane].sort()
    pick, flags, judgment = decide(uses, free, lo, hi, ends)
    origin = meter ^ (mode == "shadow")
    outside = tuple(
        t
        for (t, _), finish in zip(day, outgoing[origin], strict=True)
        if finish > t + 5
    )
    inside = tuple(
        t
        for (t, _), finish in zip(day, work[1 - origin][0], strict=True)
        if finish > t + 5
    )
    return (pick, flags, judgment), origin, outside, inside


def check_second(group):
    assert (group["first"], group["last"]) in ((161, 170), (52001, 52400))
    for kind, table in group["device"].items():
        for mode, expected in table["digest"].items():
            h = hashlib.sha256()
            for seed in range(group["first"], group["last"] + 1):
                for pos in (0, 1):
                    for target in (0, 1):
                        (_, _, verdict), origin, failures, _ = open_shift(
                            kind, seed, mode, pos, target
                        )
                        h.update(
                            (
                                json.dumps(
                                    [seed, pos, target, verdict, origin, failures]
                                )
                                + "\n"
                            ).encode()
                        )
            assert h.hexdigest() == expected, (kind, mode)
    print(
        "Ordinal and tick checks for all meter delays",
        group["first"],
        group["last"],
        flush=True,
    )


def peak(kind, requests, with_spare):
    vehicle = kind == "cart"
    tokens = (3 if with_spare else 2) if vehicle else (13 if with_spare else 9)
    countdown = []
    held = 0
    line = deque(requests)
    wrong = []
    for tick in range(180, requests[-1][0] + 22 * 8 + 1):
        if vehicle:
            countdown = [n - 1 for n in countdown if n > 1]
            held = len(countdown)
        else:
            held = max(held - 1, 0)
        while line and line[0][0] <= tick:
            due, n = line[0]
            demand = 1 if vehicle else n
            if held + demand > tokens:
                break
            line.popleft()
            if tick > due + 5:
                wrong.append(due)
            held += demand
            if vehicle:
                countdown.append(n)
    assert not line
    return tuple(wrong)


def matrix(start, end):
    out = {}
    for kind in ("cart", "tank"):
        h = hashlib.sha256()
        summary = {}
        displays = {}
        for seed in range(start, end + 1):
            rush = inputs(seed)[1][10:]
            base, plus = (peak(kind, rush, flag) for flag in (False, True))
            for mode in ("gate", "decoy", "exit", "steady", "extra", "switch"):
                report = summary.setdefault(mode, {})
                marks = displays.setdefault(mode, Counter())
                for pos in (0, 1):
                    for who in (0, 1):
                        observed, origin, before, local = open_shift(
                            kind, seed, mode, pos, who
                        )
                        choice, flags, (old, new, *_) = observed
                        target = origin ^ (mode == "switch")
                        before = tuple(t for t in before if t < 180)
                        local = tuple(t for t in local if t < 180)
                        marks["days"] += 1
                        marks["one_mark"] += flags.count(None) == 1
                        marks["both_marked"] += flags.count(None) == 0
                        marks["different_from_guarded"] += choice != new
                        marks["different_from_original"] += choice != old
                        for home in range(2):
                            original = before + (plus if home == target else base)
                            other = local + (base if home == target else plus)
                            for tag, pick in (
                                ("erase", None),
                                ("local", choice),
                                ("fixed", old),
                                ("guarded", new),
                                ("oracle", target),
                            ):
                                dest = pick if pick is not None else home
                                after = before + (plus if dest == target else base)
                                left = local + (base if dest == target else plus)
                                none = before + base
                                row = (
                                    seed,
                                    mode,
                                    pos,
                                    who,
                                    home,
                                    tag,
                                    pick,
                                    flags,
                                    origin,
                                    target,
                                    dest,
                                    none,
                                    original,
                                    after,
                                    other,
                                    left,
                                    len(original) - len(after),
                                    len(left) - len(other),
                                )
                                h.update((json.dumps(row) + "\n").encode())
                                c = report.setdefault(tag, Counter())
                                c["comparisons"] += 1
                                c["decided"] += pick is not None
                                c["moved"] += dest != home
                                c["moved_toward_external"] += (
                                    dest != home and dest == target
                                )
                                c["moved_away_from_external"] += (
                                    dest != home and dest != target
                                )
                                c["failed_without_spare"] += bool(none)
                                c["already_failed"] += bool(before)
                                c["failed_at_home"] += bool(original)
                                c["failed_after"] += bool(after)
                                c["outside_before"] += len(original)
                                c["outside_after"] += len(after)
                                c["inside_before"] += len(other)
                                c["inside_after"] += len(left)
                                c["outside_saved"] += len(original) - len(after)
                                c["inside_cost"] += len(left) - len(other)
                                first_a, first_b = (
                                    next(iter(seq), float("inf"))
                                    for seq in (original, after)
                                )
                                if first_a == first_b:
                                    c["same"] += 1
                                elif first_a < first_b:
                                    c["postponed" if after else "avoided"] += 1
                                else:
                                    c["sooner" if original else "introduced"] += 1
        out[kind] = dict(digest=h.hexdigest(), results=summary, observations=displays)
    return out


def check_third(group):
    assert (group["first"], group["last"]) in ((261, 270), (53001, 53400))
    for kind, fields in matrix(group["first"], group["last"]).items():
        for key, value in fields.items():
            assert group["devices"][kind][key] == value, (kind, key)
    print(
        "Local marks, stock, both recipients and first mistakes match",
        group["first"],
        group["last"],
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", type=Path)
    parser.add_argument("--delay-only", action="store_true")
    options = parser.parse_args()
    if options.dev:
        check_third(json.loads(options.dev.read_bytes()))
    else:
        for record in json.loads((ROOT / "transfer.json").read_bytes()).values():
            check_second(record)
        if not options.delay_only:
            for record in json.loads((ROOT / "matrix.json").read_bytes()).values():
                check_third(record)
