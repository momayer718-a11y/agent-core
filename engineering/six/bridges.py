"""Read earlier published synthetic timelines. Keep condition checks separate."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import absence
import earlier
import warm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if (ROOT / "corework/contrast.py").exists():
    sys.path.insert(0, str(ROOT))
from corework.contrast import contrast
from corework.pairing import pair_balance


def combine(arms):
    order = {}
    events = []
    for label, rows in zip(("left", "right"), arms, strict=True):
        for side, work in rows.items():
            ids = [r[0] for r in work]
            assert order.setdefault(side, ids) == ids
            for key, a, w, s, d, k, receipt in work:
                for kind, v in zip(
                    ("arrive", "wait", "send", "done", "known"),
                    (a, w, s, d, k),
                    strict=True,
                ):
                    seen = (a if kind == "wait" else v) if receipt is None else receipt
                    events.append(
                        dict(arm=label, id=key, kind=kind, value=v, seen=seen)
                    )
    return dict(order=order, events=sorted(events, key=lambda x: x["seen"]))


def convert(old):
    # A declared reconstruction, not a claim that every old log recorded intent.
    by_arm = []
    for label in ("base", "trial"):
        target = {}
        for e in old["events"]:
            if label != e["arm"]:
                continue
            key = e["id"]
            side, a, _, _ = old["jobs"][key]
            sent, _, end = e["times"]
            delay = sent - old["ready"][key]
            target.setdefault(side, []).append(
                (key, a, delay, sent, end, end, e["seen"])
            )
        by_arm.append(
            {s: sorted(group, key=lambda x: x[1]) for s, group in target.items()}
        )
    return by_arm


def summary(s):
    return dict(
        local=s["local"]["id"],
        action=s["action"]["id"],
        relation=s["relation"],
        minimum=s["fixed_rule"]["local"]["minimum"],
        paired=s["costs"]["paired"],
        change=s["costs"]["change"][-1],
    )


def worked(data):
    return {
        s: [
            (s + str(i), r[j][0], r[j][1], r[j][2], r[j][-1], r[j][-1], None)
            for i, r in enumerate(data, 1)
        ]
        for j, s in enumerate("AB")
    }


def observe(runs, at):
    view = contrast(combine([worked(r) for r in runs]), 1000, focus=at)
    assert view["complete"] and not view["execution_authorized"]
    return view


def central():
    cal = earlier.calendar(71001, 1)
    one = observe([earlier.play(cal, move, "both") for move in (False, True)], "A45")
    a = one["sides"]["A"]
    assert a["local"]["id"] == a["action"]["id"] == "A45"
    assert one["focus"]["decision"]["difference"] == {
        "from": "A44",
        "field": "done_after",
        "values": [5, 4],
    }
    assert one["external"]["value"]["at"] == 293
    d = next(
        v
        for flags, j, v in absence.grids(9, "one")
        if j == 8 and flags == (0,) * 8 + (1,)
    )
    permanent = next(
        v for flags, j, v in absence.grids(9, "gone") if flags == (0,) * 8 + (1,)
    )
    two = observe([absence.play(d, "keep"), absence.play(permanent, 1)], "A22")
    assert two["sides"]["A"]["fixed_rule"]["local"]["minimum"] == 1
    assert two["sides"]["A"]["relation"] == "action_only"
    ex = json.loads((HERE / "warm_hold.json").read_bytes())["cases"]["counterexample"]
    day = tuple(ex["calendar"])
    three = observe([warm.play(day, 4, x, "learn") for x in ("gone", "broken")], "A23")
    assert three["sides"]["A"]["relation"] == "neither"
    assert three["sides"]["A"]["costs"]["slower_right"] == ["A23"]
    return {
        k: {
            "A": summary(view["sides"]["A"]),
            "B": summary(view["sides"]["B"]),
            "first_receipt": view["external"]["value"]["at"],
        }
        for k, view in (("first", one), ("second", two), ("third", three))
    }


def previous():
    import examples
    import intake

    result = {}
    situations = {}
    for scene in ("free", "busy"):
        arms = convert(examples.case(scene))
        situations[scene] = arms
        view = contrast(combine(arms), 100, focus="a5")
        x = view["sides"]["a"]
        assert (
            x["relation"] == "action_only" and x["fixed_rule"]["local"]["minimum"] == 1
        )
        result[scene] = {k: summary(v) for k, v in view["sides"].items()}
    assert result["free"]["a"]["change"] < 0 < result["busy"]["a"]["change"]
    for j in (0, 1):
        view = contrast(combine([s[j] for s in situations.values()]), 100)
        assert view["sides"]["a"]["relation"] == "neither"
    base, first, last = intake.fixture()
    data = combine(convert({**base, "events": first + last}))
    left = contrast(data, 31, focus="cedar3")
    right = contrast(data, 34, focus="cedar3")
    assert left["missing"]["right"] == {
        "cedar2": ["arrive", "wait", "send", "done", "known"]
    }
    assert left["focus"]["sources"][1]["frame"] is None
    assert right["focus"]["sources"][1]["frame"][-1] == [12, 6, 6, 7, 7]
    assert right["focus"]["sources"][1]["ready"] == [33, 33]
    assert right["sides"]["cedar"]["costs"]["slower_right"] == ["cedar2"]
    result["cedar"] = dict(
        known=19,
        decision=24,
        receipt=33,
        early=summary(left["sides"]["cedar"]),
        later=summary(right["sides"]["cedar"]),
    )
    return result


def shifted(sample):
    import match

    data, _ = match.load(sample)
    counts = Counter()
    for j in range(576):
        old = None
        for k in (j, (j - 36) % 576):
            p = match.packet(data, j, k)
            permission = pair_balance(p, 129)
            candidate = contrast(
                combine(
                    convert(
                        {
                            **p["base"],
                            "events": p["base"]["events"] + p["trial"]["events"],
                        }
                    )
                ),
                129,
            )
            assert candidate["complete"] and not candidate["execution_authorized"]
            if old is None:
                assert permission["pairing"] == "matched"
                old = candidate
                counts["matched"] += 1
                continue
            counts["offset"] += 1
            if permission["pairing"] != "different":
                counts["compatible"] += 1
                continue
            assert permission["view"] is None
            counts["blocked"] += 1
            counts["unchanged_history"] += candidate["evidence"] == old["evidence"]
            for side in ("A", "B"):
                x, y = old["sides"][side], candidate["sides"][side]
                counts["same_first_positions"] += (
                    x["local"]["id"] == y["local"]["id"]
                    and x["action"]["id"] == y["action"]["id"]
                )
            counts["wrong_sign"] += any(
                (old["sides"][s]["costs"]["change"][-1] < 0)
                != (candidate["sides"][s]["costs"]["change"][-1] < 0)
                for s in ("A", "B")
            )
    assert counts["blocked"] and counts["blocked"] + counts["compatible"] == 576
    return counts


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--e1", type=Path)
    p.add_argument("--full", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    sys.path.insert(0, str(args.root / "engineering/five"))
    result = {"central": central(), "previous": previous()}
    if args.full:
        result["offset"] = shifted(args.e1)
    if args.check:
        old = json.loads((HERE / "bridges.json").read_bytes())
        assert all(result[k] == old[k] for k in result)
        print("Previous and current synthetic comparisons verified.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
