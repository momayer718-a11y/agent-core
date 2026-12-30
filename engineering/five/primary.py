"""A pair of local histories. All cross-side comparisons happen after service."""

import argparse
import json
import random
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAYS = {"dev": (501, 508), "hold": (61001, 61256)}
KINDS = ("gate", "dock")
SCENES = ("aligned", "offset", "free", "stop", "start", "none", "shared")
RULES = ("now", "always", "copy", "coin", "local", "frozen", "shuffle", "exchange")


def local(memory):
    """Two observed intervals per finished job. Strict preference, two of each."""
    cost = [0, 0]
    count = [0, 0]
    for wait, elapsed in memory:
        count[wait] += 1
        cost[wait] += elapsed
    return int(min(count) >= 2 and cost[1] * count[0] < cost[0] * count[1])


def draw(seed):
    def vector(name, maximum):
        source = random.Random(f"{seed}/{name}")
        return [source.randrange(maximum) for _ in range(96)]

    return {
        name: vector(name, maximum)
        for tag, size in (
            ("tie", 2),
            ("prep", 4),
            ("shift", 2),
            ("work", 3),
            ("coin", 2),
        )
        for name, maximum in (
            [(tag, size)] if tag == "tie" else [(tag + str(j), size) for j in range(2)]
        )
    }


def work(raw, kind, scene, flip=False):
    waves = []
    for i in range(96):
        fee = 3
        if scene == "free" or scene == "stop" and i >= 48 or scene == "start" and i < 48:
            fee = 0
        duo = []
        for name in ("1", "0") if flip else ("0", "1"):
            due = i * 12 + (raw["shift" + name][i] if scene == "offset" else 0)
            prep = int(
                scene != "none" and raw["prep" + ("0" if scene == "shared" else name)][i] == 0
            )
            service = 1 if kind == "gate" else raw["work" + name][i] + 1
            duo.append((due, prep, service, raw["coin" + name][i]))
        waves.append((duo, raw["tie"][i] ^ int(flip), fee))
    return waves


def run(waves, kind, rule, plan=None):
    memory = [[], []]
    trace = []
    # Rows contain only actual decisions and outcomes, never a label of success.
    for i, (duo, priority, fee) in enumerate(waves):
        send = []
        for s, (due, prep, _, coin) in enumerate(duo):
            wait = prep
            if not prep:
                if rule in ("local", "frozen"):
                    wait = local(memory[s])
                elif rule == "always":
                    wait = 1
                elif rule == "copy":
                    wait = memory[s][-1][0] if memory[s] else 0
                elif rule == "coin":
                    wait = coin
                elif plan is not None:
                    wait = plan[s][i]
                else:
                    assert rule == "now"
            send.append(due + wait)
        begin = list(send)
        if send[0] == send[1]:
            begin = [send[0] + fee] * 2
            if kind == "gate":
                begin[1 - priority] += 1
        data = []
        for s, (due, prep, cost, _) in enumerate(duo):
            finish = begin[s] + cost
            assert finish <= (i + 1) * 12
            if rule != "frozen" or i < 48:
                memory[s] = (memory[s] + [(send[s] - due, finish - due)])[-16:]
            data.append((due, prep, send[s], begin[s], finish))
        trace.append(tuple(data))
    return trace


def trials(waves, kind, seed):
    outputs = {}
    for rule in RULES[:6]:
        outputs[rule] = run(waves, kind, rule)
    effective = [
        [int(not r[s][1] and r[s][2] > r[s][0]) for r in outputs["local"]] for s in range(2)
    ]
    outputs["exchange"] = run(waves, kind, "exchange", effective[::-1])
    plan = [side[:] for side in effective]
    for s in range(2):
        rng = random.Random(f"{seed}/mix{s}")
        for start in (0, 48):
            slots = [i for i in range(start, start + 48) if not waves[i][0][s][1]]
            values = [plan[s][i] for i in slots]
            rng.shuffle(values)
            for i, v in zip(slots, values, strict=True):
                plan[s][i] = v
    outputs["shuffle"] = run(waves, kind, "shuffle", plan)
    return outputs


def compare(base, trial):
    result = Counter(held=0)
    first = effect = None
    harmed = False
    joint = True
    for s in range(2):
        old = [r[s][-1] - r[s][0] for r in base]
        new = [r[s][-1] - r[s][0] for r in trial]
        saved = sum(old) - sum(new)
        worse = max(new) > max(old) or sum(t > 4 for t in new) > sum(t > 4 for t in old)
        joint &= saved > 0 and not worse
        harmed |= saved < 0 or worse
        result["saved"] += saved
        result["slower"] += sum(a < b for a, b in zip(old, new, strict=True))
        result["faster"] += sum(a > b for a, b in zip(old, new, strict=True))
    for i, (a, b) in enumerate(zip(base, trial, strict=True), 1):
        result["together"] += int(b[0][2] == b[1][2])
        for j in range(2):
            assert b[j][:2] == a[j][:2] and a[j][2] <= b[j][2] <= b[j][0] + 1
            if b[j][2] > a[j][2]:
                result["held"] += 1
                if first is None:
                    first = i
            if b[j][-1] != a[j][-1] and effect is None:
                effect = i
    result.update(
        days=1,
        joint=int(joint),
        harmed=int(harmed),
        clean=int(joint and not result["slower"]),
        piece_loss=int(result["slower"] > 0),
        changed=int(first is not None),
        positive_with_harm=int(harmed and result["saved"] > 0),
        moved_only=int(result["saved"] == 0 and result["slower"] > 0),
    )
    return result, first, effect


def runset(name):
    start, end = DAYS[name]
    days = {k: draw(k) for k in range(start, end + 1)}
    out = {"first": start, "last": end, "devices": {}}
    for kind in KINDS:
        table = {}
        for scene in SCENES:
            sums = {r: {k: Counter() for k in ("whole", "first", "second")} for r in RULES}
            samples = {}
            digest = sha256()
            for seed, raw in days.items():
                waves = work(raw, kind, scene)
                rows = trials(waves, kind, seed)
                plain = rows["now"]
                local_run = rows["local"]
                reversed_world = run(work(raw, kind, scene, True), kind, "local")
                assert [row[::-1] for row in reversed_world] == local_run
                assert local_run[0] == plain[0] and local_run[:48] == rows["frozen"][:48]
                for s in range(2):
                    for l, h in ((0, 48), (48, 96)):

                        def count(track, s=s, l=l, h=h):
                            return sum(row[s][2] - row[s][0] - row[s][1] for row in track[l:h])

                        assert count(local_run) == count(rows["shuffle"])
                for rule in RULES:
                    trace = rows[rule]
                    digest.update(json.dumps(trace, separators=(",", ":")).encode())
                    for key, lower, upper in (
                        ("first", 0, 48),
                        ("second", 48, 96),
                        ("whole", 0, 96),
                    ):
                        c, first, effect = compare(plain[lower:upper], trace[lower:upper])
                        sums[rule][key].update(c)
                        if rule == "local" and key == "whole":
                            case = {
                                "seed": seed,
                                "wait": first,
                                "effect": effect,
                                "joint": c["joint"],
                                "harmed": c["harmed"],
                                "saved": c["saved"],
                                "slower": c["slower"],
                            }
                            samples.setdefault("first", case)
                            for metric in (
                                "joint",
                                "harmed",
                                "changed",
                                "positive_with_harm",
                                "clean",
                            ):
                                if c[metric]:
                                    samples.setdefault(metric, case)
            table[scene] = {
                "counts": sums,
                "samples": samples,
                "trace_digest": digest.hexdigest(),
            }
        c = table["aligned"]["counts"]
        joint = c["local"]["whole"]["joint"]
        mix = c["shuffle"]["whole"]["joint"]
        n = end - start + 1
        out["devices"][kind] = {
            "scenes": table,
            "coverage": joint * 4 >= n,
            "timing": 10 * (joint - mix) > n,
        }
    out["passed"] = all(k["coverage"] and k["timing"] for k in out["devices"].values())
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("group", choices=DAYS)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    res = runset(args.group)
    if args.check:
        if res != json.loads((HERE / ("primary_" + args.group + ".json")).read_bytes()):
            raise SystemExit("primary reproduction differs")
        print("Matched paired records, counts, cases and trace digests", args.group)
    else:
        print(json.dumps(res, indent=2, sort_keys=True))
