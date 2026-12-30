"""Independent clock-by-clock cooling and receipt simulation for the fifth question."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ARMS = ("now", "wait", "both", "mix", "left", "right")
TYPES = ("shared", "long", "short", "split", "hot", "steady", "three", "five")


def schedule(seed, setting):
    result = []
    for side in range(2):
        rand = random.Random(str(seed) + "/plate/" + str(side))
        t = rand.randint(0, 9)
        r = [t]
        for _ in range(95):
            if setting in ("three", "five", "steady"):
                v = {"three": 1, "five": 2, "steady": 0}[setting]
                t += rand.randint(10 - v, 10 + v)
            else:
                i = rand.randint(0, 15)
                t += 9 if i == 0 else 11 if i == 15 else 10
            r.append(t)
        result.append(r)
    return result


def replay(clocks, scene, arm, preset=None):
    arrivals = defaultdict(list)
    for s, ticks in enumerate(clocks):
        for i, t in enumerate(ticks):
            arrivals[t].append((s, i))
    receipts = defaultdict(list)
    offers = defaultdict(list)
    rows = [[], []]
    next_hot = [None, None]
    last_busy = [None, None]
    hold = {"short": 3, "long": 5}.get(scene, 4)
    switches = 0
    for t in range(max(arrivals) + 7):
        # Finish work before new arrivals. Each process only sees its own prior work.
        for source, side, at, sent in receipts.get(t, ()):
            last_busy[source] = t
            rows[side].append([at, sent, t])
        for s, i in arrivals.get(t, ()):
            assert len(rows[s]) == i
            if preset is None:
                decision = int(arm == "wait")
                if (
                    arm == "both" or (arm == "left" and s == 0) or (arm == "right" and s == 1)
                ) and i >= 4:
                    at, sent, done = rows[s][-1]
                    recent = {end - h for _, h, end in rows[s][-16:]}
                    decision = int(
                        at == sent and len(recent) > 1 and done - sent == min(recent)
                    )
            else:
                decision = preset[s][i]
            offers[t + decision].append((s, t))
        for side, at in offers.get(t, ()):
            source = side if scene == "split" else 0
            ready = next_hot[source]
            if scene == "hot":
                finish = t + 1
            elif ready is not None and ready >= t:
                finish = ready + 1
            elif last_busy[source] is not None and t - last_busy[source] <= hold:
                finish = t + 1
            else:
                next_hot[source] = t + 3
                switches += 1
                finish = t + 4
            receipts[finish].append((source, side, at, t))
    assert all(len(v) == 96 for v in rows)
    return [rows, switches]


def compare(origin, new):
    def elapsed(r):
        return [[e - a for a, _, e in seq] for seq in r[0]]

    before, after = elapsed(origin), elapsed(new)
    fields = dict(days=1, starts=new[1], avoided=origin[1] - new[1])
    bad = False
    for s, tag in enumerate(("a_", "b_")):
        x, y = before[s], after[s]
        fields[tag + "held"] = sum(t - a for a, t, _ in new[0][s])
        fields[tag + "saved"] = sum(x) - sum(y)
        fields[tag + "late"] = sum(z >= 5 for z in y) - sum(z >= 5 for z in x)
        fields[tag + "slower"] = sum(v < z for v, z in zip(x, y, strict=True))
        if max(x) < max(y) or sum(x) < sum(y) or fields[tag + "late"] > 0:
            bad = True
    fields["held"] = fields["a_held"] + fields["b_held"]
    fields["net"] = fields["a_saved"] + fields["b_saved"]
    fields["slower"] = fields["a_slower"] + fields["b_slower"]
    fields["totals_down"] = int(fields["a_saved"] > 0 and fields["b_saved"] > 0)
    fields["harmed"] = int(bad)
    fields["joint"] = int(bool(fields["totals_down"]) and not bad)
    fields["clean"] = int(fields["joint"] == 1 and not fields["slower"])
    return fields


def first_change(left, right, first):
    if first is None:
        return {"none": 1}
    t, j, num = first
    delta = [
        [b[2] - a[2] for a, b in zip(x, y, strict=True)]
        for x, y in zip(left[0], right[0], strict=True)
    ]
    first_cost = delta[j][num]
    assert first_cost <= 0
    d = dict(
        action=1,
        opening_saved=first_cost,
        later=int(first_cost < 0),
        same=int(first_cost == 0),
        starts_avoided=right[1] - left[1],
        peer_all=sum(delta[1 - j]),
    )
    for tag, s in (("peer", 1 - j), ("own", j)):
        keep = [v for n, v in enumerate(delta[s]) if left[0][s][n][0] > t]
        d[tag + "_earlier"] = int(max([0] + keep) > 0)
        d[tag + "_later"] = int(min([0] + keep) < 0)
        d[tag + "_net"] = sum(keep)
        d[tag + "_positive"] = int(sum(keep) > 0)
    d["later_both"] = int(d["peer_positive"] == d["own_positive"] == 1)
    d["paid_both"] = int(all(sum(q) > 0 for q in delta))
    return d


def verify(file):
    data = json.loads((HERE / file).read_bytes())
    a, b = data["first"], data["last"]
    assert (a, b) in ((581, 588), (66001, 66320))
    assert set(data["scenes"]) == set(TYPES)
    for scene, body in data["scenes"].items():
        h = sha256()
        scores = {name: Counter() for name in ARMS}
        influence = {side: Counter() for side in ("a", "b")}
        firsts = Counter()
        examples = {}
        for seed in range(a, b + 1):
            clocks = schedule(seed, scene)
            runs = {arm: replay(clocks, scene, arm) for arm in ARMS if arm != "mix"}
            plans = [[t - a for a, t, _ in seq] for seq in runs["both"][0]]
            mixed = []
            for s, plan in enumerate(plans):
                rand = random.Random(str(seed) + "/place/" + str(s))
                row = plan.copy()
                for start in (0, 48):
                    v = row[start : start + 48]
                    rand.shuffle(v)
                    row[start : start + 48] = v
                mixed.append(row)
            runs["mix"] = replay(clocks, scene, "mix", mixed)
            opportunities = sorted(
                [q[0], s, n]
                for s, seq in enumerate(runs["both"][0])
                for n, q in enumerate(seq)
                if q[0] < q[1]
            )
            first = opportunities[0] if opportunities else None
            removed = None
            if first:
                _, s, n = first
                plans[s][n] = 0
                removed = replay(clocks, scene, "remove", plans)
            h.update(
                json.dumps(
                    [runs, first, removed], sort_keys=True, separators=(",", ":")
                ).encode()
            )
            daily = {k: compare(runs["now"], r) for k, r in runs.items()}
            for k, fields in daily.items():
                scores[k].update(fields)
            for s, without, peer in (("a", "right", "b_saved"), ("b", "left", "a_saved")):
                diff = daily["both"][peer] - daily[without][peer]
                influence[s].update(
                    faster=int(diff > 0),
                    slower=int(diff < 0),
                    same=int(diff == 0),
                    other_saved=diff,
                    avoided=runs[without][1] - runs["both"][1],
                )
            impact = first_change(runs["both"], removed, first)
            firsts.update(impact)
            item = dict(seed=seed, counts=daily["both"], first=first, impact=impact)
            examples.setdefault("first", item)
            for key in ("joint", "harmed", "totals_down"):
                if daily["both"][key]:
                    examples.setdefault(key, item)
            if impact.get("paid_both"):
                examples.setdefault("payment", item)
        assert h.hexdigest() == body["digest"], scene
        assert body["totals"] == scores and body["first_switch"] == firsts
        assert body["enable"] == influence and body["examples"] == examples
        print(scene, a, b, "all timing, temperature and intervention records agree", flush=True)
    actual = data["scenes"]["shared"]["totals"]
    assert data["coverage"] == (actual["both"]["joint"] / (b - a + 1) >= 0.25)
    assert data["timing"] == (
        (actual["both"]["joint"] - actual["mix"]["joint"]) / (b - a + 1) > 0.1
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    for f in sys.argv[1:] or ("warmth_dev.json", "warmth_hold.json"):
        verify(f)
