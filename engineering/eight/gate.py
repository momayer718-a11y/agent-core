"""Two contact plates. The material is already prepared before the queue moves."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random

HERE = Path(__file__).parent
RANGES = {"dev": (101, 116), "hold": (81001, 81512)}
WORLDS = ("long", "clash", "linked")
METHODS = (
    "plate",
    "direct",
    "sleeve",
    "queue",
    "skip_late",
    "only_direct",
    "swap",
    "shift",
    "erase",
)
PROBS = (0, 1, 4, 8, 12, 15, 16, 8)


def arrivals(seed, p):
    rng = Random(seed)
    return tuple(6 if rng.randrange(16) < p else 4 for _ in range(64))


def work(world, r, delay):
    assert r == 4 or not delay
    send = r + 2 * delay
    clean = 2 * int(world == "clash" and send == 4)
    b_service = 4 if world == "long" or (world == "linked" and r == 4) else 2
    b_start = 4 + clean
    b_end = b_start + b_service
    start = max(send, b_end)
    return (r, send, start, start + 2 + delay, b_start, b_end)


def choose(method, tabs):
    if method == "direct":
        return False
    if method == "sleeve":
        return True
    if None in tabs.values():
        return False
    a, b = tabs.values()
    return a + 1 < b if method == "swap" else b + 1 < a


def run(world, day, method, baseline=None):
    tabs = {4: None, 6: None}
    first = day.index(6) if 6 in day else -1
    if method == "shift":
        sel = [s > r for r, s, *_ in baseline if r == 4]
        rotated = iter(sel[-1:] + sel[:-1])
    rows = []
    for i, r in enumerate(day):
        delay = r == 4 and (
            next(rotated) if method == "shift" else choose(method, tabs)
        )
        row = work(world, r, delay)
        rows.append(row)
        _, send, start, *_ = row
        if (
            method == "erase"
            and i == first
            or method == "skip_late"
            and r == 6
            or method == "only_direct"
            and delay
        ):
            continue
        tabs[send] = start - send if method == "queue" else start
    return rows


def totals(rows, other, eligible):
    # All costs include the original receipt of materials and the final drain.
    counts = Counter()
    delayed = [i for i, (r, s, *_) in enumerate(rows) if r < s]
    first = min(delayed, default=len(rows))
    counts["days"] = 1
    counts["changed_days"] = int(bool(delayed))
    for i, ((r, s, start, finish, bs, be), (alt_a, alt_b)) in enumerate(
        zip(rows, other)
    ):
        # Other is the alternative for the same piece, never a future state.
        harm = finish > alt_a or be > alt_b
        counts.update(
            dict(
                pieces=1,
                early=r == 4,
                natural=r == 6,
                delay=s > r,
                a=finish,
                b=be,
                b_elapsed=be - 4,
                a_late=finish > 10,
                b_late=be > 8,
                wait=start - s,
                drain=max(finish, be),
                a_hurt=finish > alt_a,
                b_hurt=be > alt_b,
                split=(finish - alt_a) * (be - alt_b) < 0,
                error=harm,
                qualified=eligible[i],
                qualified_error=eligible[i] and harm,
                before_first_error=i < first and harm,
                first_error=i == first and harm,
                after_first_error=i > first and harm,
                tail_error=i >= 48 and harm,
                tail_a=finish if i >= 48 else 0,
                tail_b=be if i >= 48 else 0,
            )
        )
    counts["error_days"] = int(counts["error"] > 0)
    counts["qualified_error_days"] = int(counts["qualified_error"] > 0)
    return counts


def group(split, audit=False):
    if audit:
        from gate_check import check
    lo, hi = RANGES[split]
    acc = {w: {m: Counter() for m in METHODS} for w in WORLDS}
    meta = Counter()
    seen = sha256()
    sample = None
    for index, seed in enumerate(range(lo, hi + 1)):
        p = PROBS[index % len(PROBS)]
        day = arrivals(seed, p)
        eligible = [r == 4 and len(set(day[:i])) == 2 for i, r in enumerate(day)]
        ready = any(eligible)
        meta.update(
            dict(
                days=1,
                all_early=6 not in day,
                all_late=4 not in day,
                mixed_no_chance=(len(set(day)) == 2 and not ready),
                opportunity=ready,
                eligible=sum(eligible),
            )
        )
        book = {}
        for w in WORLDS:
            tracks = {}
            for m in METHODS:
                rows = run(w, day, m, tracks.get("plate"))
                tracks[m] = rows
                other = [work(w, r, r == s == 4)[3::2] for r, s, *_ in rows]
                stats = totals(rows, other, eligible)
                if audit:
                    check(day, w, m, rows, stats, seed, p)
                acc[w][m].update(stats)
                seen.update(bytes(x for row in rows for x in row))
            changed = sum(x != y for x, y in zip(tracks["plate"], tracks["erase"]))
            meta[w + "_erased_days"] += int(changed > 0)
            meta[w + "_erased_moves"] += changed
            book[w] = tracks["plate"]
        a, b = book["clash"], book["linked"]
        j = next((i for i, r in enumerate(a) if r[0] != r[1]), len(day))
        assert [r[:4] for r in a[:j]] == [r[:4] for r in b[:j]]
        if ready:
            assert j == eligible.index(True) and a[j][:2] == b[j][:2]
            meta["same_prefix"] += 1
            if sample is None:
                sample = dict(
                    seed=seed, first=j + 1, plate={w: book[w][: j + 2] for w in WORLDS}
                )
        else:
            assert j == len(day)
    return dict(
        seeds=[lo, hi],
        traces=seen.hexdigest(),
        observations=meta,
        sample=sample,
        results=acc,
    )


def emit(name, fn):
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=["dev", "hold"])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    raw = (
        json.dumps(fn(a.split, True), ensure_ascii=False, indent=2, sort_keys=True)
        + "\n"
    )
    if a.check:
        assert (HERE / (name + "_" + a.split + ".json")).read_text() == raw
        print(name, a.split, "OK")
    else:
        print(raw, end="")


if __name__ == "__main__":
    emit("gate", group)
