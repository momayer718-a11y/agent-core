"""Offline import of the pre-existing schedules. No replay feeds the original actors."""

import argparse
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/precedent.py").is_file():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.precedent import review

import columns
import occupied
from columns_check import enqueue
from occupied_check import queue


def pack(tasks, labels, mode):
    # In study one the choice waits for all readings. In study five both
    # contacts are already known at handoff and no new pressure can arrive
    # during local preparation. Its paired bill includes C from clock zero.
    has_c = mode != "five"
    order = {"A": ["a"], "B": ["b"]}
    limits = {"A": 12, "B": 2}
    if has_c:
        order["C"] = ["c"]
        limits["C"] = 10
    cols = labels.copy()
    if has_c and mode != "contacts":
        cols.append("occupancy")
    required = labels + ["service"] + (["occupancy"] if has_c else [])
    plan = dict(
        anchor="a",
        base=2,
        trial=0,
        columns=cols,
        decisions=[],
        scope=dict(order=order, primary=["A", "B"], limits=limits, required=required),
    )
    events = []
    truth = []
    for ix, (features, w, old, now) in enumerate(tasks):
        at = 32 * ix
        name = f"r{ix + 1}"
        start = 0 if has_c else old[0]
        plan["decisions"].append(dict(id=name, at=at + start))
        values = {**dict(zip(labels, features, strict=True)), "service": 2}
        if has_c:
            values["occupancy"] = old[8]
        for n in cols:
            known = (
                at + start + (old[8] if n == "occupancy" and mode == "delayed" else 0)
            )
            events.append(
                dict(
                    kind="cue",
                    id=name,
                    column=n,
                    value=values[n],
                    known=known,
                    seen=known,
                )
            )
        events.append(dict(kind="action", id=name, value=w, seen=at + old[0]))
        records = []
        conditions = {}
        for arm, row in (("left", old), ("right", now)):
            facts = {
                "a": [start, row[1], row[2], row[4], row[4]],
                "b": [row[5], 0, row[5], row[7], row[7]],
            }
            if has_c:
                facts["c"] = [0, 0, 0, row[8], row[8]]
            conditions[arm] = {
                n: {k: [v, at + start + (v if n == "occupancy" else 0)] for k in facts}
                for n, v in values.items()
            }
            for k, data in facts.items():
                for field, u in zip(
                    ("arrive", "wait", "send", "done", "known"), data, strict=True
                ):
                    t = at + u
                    if field == "wait":
                        t = at + data[0]
                    records.append(
                        dict(
                            id=k,
                            arm=arm,
                            kind=field,
                            value=u if field == "wait" else at + u,
                            seen=t,
                        )
                    )
        ready = max(e["seen"] for e in records)
        assert ready < at + 32
        events.append(
            dict(
                kind="pair",
                id=name,
                case=dict(order=order, events=sorted(records, key=lambda e: e["seen"])),
                conditions=conditions,
                ready=ready,
                seen=ready,
            )
        )
        dif = {"a": now[4] - old[4], "b": now[7] - old[7]}
        if has_c:
            dif["c"] = 0
        truth.append(dif)
    return {"plan": plan, "events": sorted(events, key=lambda e: e["seen"])}, truth


def records(seed, mode):
    if mode == "five":
        pair, inputs = columns.schedule(seed)
        trace = columns.play(pair, inputs, "short")
        for v, r in zip(inputs, trace, strict=True):
            t, rival = sum(v[h] for h in pair), r[5]
            assert r == enqueue(t, r[1], rival)
            yield v, r[1], enqueue(t, 2, rival), enqueue(t, 0, rival)
    else:
        slow, x, c = occupied.supply(seed)
        x, c = x[:128], c[:128]
        duration = {p: occupied.prep(slow, p) for p in x}
        rows, _ = occupied.play(
            {q: occupied.prep(slow, q) for q in occupied.ITEMS}, x, c, "raw"
        )
        for job, v, r in zip(x, c, rows, strict=True):
            t = duration[job]
            assert r[:9] == queue(t, v, r[1])
            yield job, r[1], queue(t, v, 2), queue(t, v, 0)


def check_one(seed, mode):
    tasks = list(records(seed, mode))
    labels = list("abcde") if mode == "five" else ["left_pad", "right_pad"]
    case, truth = pack(tasks, labels, mode)
    result = review(case, 32 * len(tasks))
    counts = Counter(days=1)
    first = None
    matches = []
    for i, row in enumerate(result["rows"]):
        p = row["prior"]
        other = row["outcome"]
        assert row["actual"] == tasks[i][1] and p["settled"] and len(p["usable"]) == i
        dif = truth[i]
        label = (
            "harm"
            if max(dif.values()) > 0
            else "gain"
            if min(dif.values()) < 0
            else "flat"
        )
        assert other["label"] == label and other["change"] == sum(dif.values())
        assert {r["id"]: r["trial"] - r["base"] for r in other["jobs"]} == dif
        if row["actual"] == 2:
            expected = False
        elif any(0 <= q < len(tasks) and tasks[q][1] == 0 for q in (i - 1, i + 1)):
            expected = False
        elif i in (0, len(tasks) - 1):
            expected = None
        else:
            expected = True
        assert row["single"] is expected
        counts.update(
            {
                "rows": 1,
                p["state"]: 1,
                "then_" + row["at_decision"]["state"]: 1,
                "cost_" + label: 1,
            }
        )
        counts["single"] += expected is True
        if p["state"] == "consistent":
            counts["support_" + label] += 1
        if p["clash"] and first is None:
            first = dict(day=seed, at=i + 1, pair=p["clash"])
        matches.append(
            [p["state"], p["support"], p["against"], p["votes"], p["clash"], label, dif]
        )
    if first:
        counts["days_with_conflict"] += 1
    if mode in ("contacts", "delayed"):
        # The last decision includes all 127 possible one-record removals.
        focus = review(case, 4096, focus="r128")["rows"][0]["prior"]
        matches.append(focus["leave_one_out"])
        assert len(matches[-1]) == 127
    return (
        counts,
        first,
        sha256(json.dumps(matches, sort_keys=True).encode()).hexdigest(),
    )


def collect(full):
    out = {}
    for name in ("five", "contacts", "delayed", "leaked"):
        n = (512 if name == "five" else 32) if full else 1
        lo = 81001 if name == "five" else 85001
        c = Counter()
        values = []
        first = None
        for seed in range(lo, lo + n):
            totals, conflict, value = check_one(seed, name)
            c.update(totals)
            first = first or conflict
            values.append(value)
        out[name] = dict(first=first, counts=c, digests=values)
    assert out["contacts"]["digests"] == out["delayed"]["digests"]
    return out


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("checks required")
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--full", action="store_true")
    args = p.parse_args()
    data = collect(args.full)
    if args.check:
        target = json.loads((HERE / "bridges.json").read_text())
        if args.full:
            assert target == data
        else:
            for key, series in data.items():
                assert series["digests"] == target[key]["digests"][:1]
        print("matched costs, timing and imported precedents verified", args.full)
    else:
        print(json.dumps(data, sort_keys=True, indent=2))
