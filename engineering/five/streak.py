"""Test the effect of switching against waiting schedules with the same budget."""

from collections import Counter, deque
from hashlib import sha256
import argparse
import json
from pathlib import Path
import random

from primary import KINDS, draw, work, local

HERE = Path(__file__).resolve().parent
SETS = {"dev": (521, 528), "hold": (62001, 62320)}
CONDITIONS = tuple(
    f"{kind}-{env}"
    for kind in ("fresh", "lasting")
    for env in ("aligned", "offset", "free", "start", "stop")
) + ("absent-none",)
RULES = (
    "now",
    "always",
    "copy",
    "mean",
    "range",
    "frozen",
    *(f"mean{n}" for n in range(4)),
    *(f"range{n}" for n in range(4)),
    "rotate",
    "transplant",
    "erase",
)


def blocks(seed):
    source = draw(seed)
    both = {"fresh": source, "absent": source}
    slow = source.copy()
    for s in ("0", "1"):
        p = source["prep" + s]
        generator = random.Random(f"{seed}/stay{s}")
        busy = [p[0]]
        for v in p[1:]:
            busy.append(v if generator.randrange(8) == 0 else busy[-1])
        slow["prep" + s] = busy
    both["lasting"] = slow
    return both


def change(memory):
    if len(memory) < 4:
        return 0
    lag = [total - gap for gap, total in memory]
    switch = lag[-1] * 2 > min(lag) + max(lag)
    return memory[-1][0] ^ int(switch)


def operate(waves, kind, rule, plan=None, when=None):
    histories = [deque(maxlen=16), deque(maxlen=16)]
    trace = []
    for i, (duo, head, penalty) in enumerate(waves):
        send = []
        for s, (a, prep, _, _) in enumerate(duo):
            memory = histories[s]
            if i == when:
                memory = histories[1 - s] if rule == "transplant" else ()
            extra = 0
            if prep:
                extra = 1
            elif plan is not None:
                extra = plan[s][i]
            elif rule == "mean":
                extra = local(memory)
            elif rule == "always":
                extra = 1
            elif rule == "copy":
                extra = memory[-1][0] if memory else 0
            elif rule in ("range", "frozen", "transplant", "erase"):
                extra = change(memory)
            else:
                assert rule == "now"
            send.append(a + extra)
        begin = send[:]
        if send[0] == send[1]:
            begin = [send[0] + penalty] * 2
            if kind == "gate":
                begin[1 - head] += 1
        pair = []
        for s, (arrival, prep, demand, _) in enumerate(duo):
            done = begin[s] + demand
            pair.append((arrival, prep, send[s], begin[s], done))
            if rule != "frozen" or i < 48:
                histories[s].append((send[s] - arrival, done - arrival))
        trace.append(tuple(pair))
    return trace


def move(rows, seed, mode):
    result = [[0] * 96 for _ in range(2)]
    for side in range(2):
        randomizer = random.Random(f"{seed}/reorder/{mode[-1]}/{side}")
        for lo in (0, 48):
            free = [i for i in range(lo, lo + 48) if not rows[i][side][1]]
            values = [rows[i][side][2] - rows[i][side][0] for i in free]
            if mode == "rotate":
                half = len(free) // 2
                values = values[half:] + values[:half]
            else:
                randomizer.shuffle(values)
            for i, v in zip(free, values, strict=True):
                result[side][i] = v
    return result


def all_runs(waves, kind, seed):
    runs = {r: operate(waves, kind, r) for r in RULES[:6]}
    for rule in RULES[6:15]:
        original = runs["mean" if rule.startswith("mean") else "range"]
        runs[rule] = operate(waves, kind, rule, move(original, seed, rule))
    trigger = next(
        (n for n, pair in enumerate(runs["range"]) if any(y[2] != y[0] + y[1] for y in pair)),
        None,
    )
    for rule in ("transplant", "erase"):
        runs[rule] = operate(waves, kind, rule, when=trigger)
    return runs, trigger


def measure(rows, lo, hi):
    values = []
    for s in range(2):
        jobs = [pair[s] for pair in rows[lo:hi]]
        elapsed = [done - at for at, _, _, _, done in jobs]
        wait = sum(offer - at - needed for at, needed, offer, _, _ in jobs)
        values.append((elapsed, sum(elapsed), max(elapsed), sum(t > 4 for t in elapsed), wait))
    return values


def outcome(plain, other):
    joint = True
    harm = False
    saved = loss = held = 0
    for a, b in zip(plain, other, strict=True):
        worse = a[2] < b[2] or a[3] < b[3]
        harm |= worse or b[1] > a[1]
        joint &= not worse and b[1] < a[1]
        saved += a[1] - b[1]
        loss += sum(x < y for x, y in zip(a[0], b[0], strict=True))
        held += b[4]
    return {
        "days": 1,
        "joint": int(joint),
        "clean": int(joint and loss == 0),
        "harmed": int(harm),
        "saved": saved,
        "slower": loss,
        "held": held,
        "loss_days": int(loss > 0),
    }


def observe(trace, plain, marks, stats):
    n = marks
    f = next(
        (
            i + 1
            for i in range(96)
            if any(y[4] != z[4] for y, z in zip(trace[i], plain[i], strict=True))
        ),
        None,
    )
    return {"first_choice": None if n is None else n + 1, "first_outcome": f, **stats}


def memory_test(tallies, records, trigger):
    source = records["range"]
    for mode in ("erase", "transplant"):
        dest = records[mode]
        assert source[:trigger] == dest[:trigger]
        if trigger is None:
            continue
        c = tallies[mode]
        c["opportunities"] += 1
        changes = [s for s in range(2) if source[trigger][s][2] != dest[trigger][s][2]]
        c["changed"] += int(bool(changes))
        c["both_changed"] += int(len(changes) == 2)
        c["other_now"] += int(
            any(source[trigger][1 - s][4] != dest[trigger][1 - s][4] for s in changes)
        )
        c["unchanged_side_affected"] += int(
            len(changes) == 1
            and source[trigger][1 - changes[0]][4] != dest[trigger][1 - changes[0]][4]
        )
        c["future_changed"] += int(source[trigger + 1 :] != dest[trigger + 1 :])


def study(group):
    start, end = SETS[group]
    draws = {s: blocks(s) for s in range(start, end + 1)}
    out = {"first": start, "last": end, "devices": {}}
    for kind in KINDS:
        table = {}
        for condition in CONDITIONS:
            pace, mode = condition.split("-")
            sums = {
                r: {part: Counter() for part in ("first", "second", "whole")} for r in RULES
            }
            examples = {}
            memory = {"transplant": Counter(), "erase": Counter()}
            signature = sha256()
            for seed, banks in draws.items():
                waves = work(banks[pace], kind, mode)
                records, trigger = all_runs(waves, kind, seed)
                assert records["range"][:48] == records["frozen"][:48]
                mirror = operate(work(banks[pace], kind, mode, True), kind, "range")
                assert records["range"] == [v[::-1] for v in mirror]
                plain = records["now"]
                memory_test(memory, records, trigger)
                for r in RULES:
                    signature.update(json.dumps(records[r], separators=(",", ":")).encode())
                for key, lo, hi in (("first", 0, 48), ("second", 48, 96), ("whole", 0, 96)):
                    old = measure(plain, lo, hi)
                    totals = {}
                    for r in RULES:
                        current = measure(records[r], lo, hi)
                        totals[r] = [u[-1] for u in current]
                        c = outcome(old, current)
                        sums[r][key].update(c)
                        if r == "range" and key == "whole":
                            shot = {"seed": seed, **observe(records[r], plain, trigger, c)}
                            examples.setdefault("first", shot)
                            if c["joint"]:
                                examples.setdefault("joint", shot)
                            if c["harmed"]:
                                examples.setdefault("harmed", shot)
                            if c["clean"]:
                                examples.setdefault("clean", shot)
                            if not c["joint"]:
                                examples.setdefault("failed", shot)
                    for r in RULES[6:15]:
                        assert totals[r] == totals["mean" if r.startswith("mean") else "range"]
            gaps = {}
            for family in ("mean", "range"):
                gaps[family] = 4 * sums[family]["whole"]["joint"] - sum(
                    sums[family + str(i)]["whole"]["joint"] for i in range(4)
                )
            table[condition] = {
                "counts": sums,
                "memory": memory,
                "examples": examples,
                "gap_x4": gaps,
                "digest": signature.hexdigest(),
            }
        main = table["lasting-aligned"]
        n = end - start + 1
        count = main["counts"]["range"]["whole"]["joint"]
        out["devices"][kind] = {
            "conditions": table,
            "coverage": 4 * count >= n,
            "timing": 10 * main["gap_x4"]["range"] > 4 * n,
            "rotation": count > main["counts"]["rotate"]["whole"]["joint"],
            "larger": main["gap_x4"]["range"] > table["fresh-aligned"]["gap_x4"]["range"],
        }
    out["passed"] = all(t["timing"] and t["coverage"] for t in out["devices"].values())
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("group", choices=SETS)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    got = study(args.group)
    if args.check:
        if json.loads((HERE / f"streak_{args.group}.json").read_bytes()) != got:
            raise SystemExit(1)
        print("Matched schedules, histories, permutations, transfers and costs", args.group)
    else:
        print(json.dumps(got, sort_keys=True, indent=2))
