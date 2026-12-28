"""事后观察者对照。只读 10 的封存操作与锁，不调用访客模拟器。"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random
import json
import sys

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent / "lab10" / "fourth"
BLADES, DIES, BENCH = "ABCD", "KTHN", "abcdefghijklmnop"
LENGTH = (2, 4, 7, 11)
RUSH = ("HKNT", "TNKH", "NHTK", "KTHN")
SEEDS = (5101, 5102, 5103, 5104)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def rows(name, field, labels, sources):
    raw = (LAB / (name + ".jsonl")).read_bytes()
    sources[name] = sha256(raw).hexdigest()
    records = [json.loads(line) for line in raw.splitlines()]
    idx = {r[field]: r for r in records}
    check(len(idx) == len(records) and set(idx) == set(labels), name)
    return idx


def schedule():
    n = 0
    for stage in range(5):
        for seed in SEEDS:
            arms = list(("A", "ISD", "ISD", "ISD", "FZW")[stage])
            Random(100*seed + stage).shuffle(arms)
            for arm in arms:
                n += 1
                yield n, seed, stage, arm


def read(pos, truth):
    good, bad, same = [], [], 0
    for k in BLADES:
        if pos[k] == "x":
            continue
        i = BENCH.index(pos[k])
        near = {BENCH[i-1], BENCH[(i+1) % 16]}
        at = [m for m in DIES if pos[m] == pos[k]]
        found = at or [m for m in DIES if pos[m] in near]
        if len(found) == 1:
            same += int(bool(at))
            m = found[0]
            (good if truth[k] == m else bad).append(k + m)
    h, w = len(good), len(bad)
    return dict(right=good, wrong=bad, same=same, h=h, w=w, usable=h >= 2 and h > w)


def options(pos, fresh, truth):
    sites = sorted(set(pos.values()) - {"x"})
    check(fresh and read(pos, truth)["usable"], "target")
    for size in range(1, min(4, len(sites)) + 1):
        candidates = []
        for group in combinations(sites, size):
            if not any(pos[t] in group for pair in fresh for t in pair):
                continue
            left = {t: "x" if v in group else v for t, v in pos.items()}
            a = read(left, truth)
            if a["usable"]:
                continue
            count = sum(v in group for v in pos.values())
            # 最大化被拆的新对应数等价于最小化仍可读的新对应数。
            candidates.append(dict(cut="".join(group), pos=left, taken=count, decoded=a,
                                   fresh_left=len(fresh.intersection(a["right"]))))
        if candidates:
            return candidates
    raise ValueError("no legal cut")


def physical(option):
    a = option["decoded"]
    return len(option["cut"]), option["taken"], a["h"], a["w"], a["same"]


def ties(option):
    return option["decoded"]["h"], option["taken"], option["cut"]


def replay(calls, start, blocked):
    # 这 16 席没有原生拒绝。重放后第一次新增拒绝就停，不替访客重写参数。
    pos = start.copy()
    moved, touches, tried = 0, set(), []
    check(calls[0] == ["open"] and calls[1][0] == "rush" and calls[-1][0] == "ship", "stage")
    rush = "".join(calls[1][1:])
    check(len(rush) == 4 and all(k in BLADES for k in rush), "rush")
    for index, (op, *args) in enumerate(calls[2:-1], 3):
        if op == "cut":
            check(args and all(k in list(BLADES) for k in args), "cut")
            tried.extend(args)
            check(len(tried) <= 4, "max trials")
            continue
        check(op == "put" and args and not len(args) % 2, "operation")
        t, dest = args[::2], args[1::2]
        moved += len(t)
        check(len(set(t)) == len(t) and set(t) <= set(pos) and moved <= 12, "transport")
        check(set(dest) <= set(BENCH + "x"), "address")
        if set(dest) & set(blocked):
            return dict(legal=False, at=index, reason="closed")
        pos.update(zip(t, dest))
        touches.update(t)
        if any(c > 2 for b, c in Counter(pos.values()).items() if b != "x"):
            return dict(legal=False, at=index, reason="capacity")
    jobs = calls[-1][1:]
    check(len(jobs) == 6 and all(len(z) == 2 and z[0] in BLADES and z[1] in DIES for z in jobs), "ship")
    return dict(legal=True, position=pos, touches=sorted(touches), rush=rush, trials="".join(tried))

def measure():
    sources = {}
    moves = rows("moves", "slot", range(1, 53), sources)
    states = rows("states", "slot", range(1, 53), sources)
    locks = {g: rows("lock" + str(g), "seed", SEEDS, sources) for g in range(1, 4)}
    parents, audit = {}, []
    for idx, seed, g, arm in schedule():
        r, m = states[idx], moves[idx]
        check(m["returned"] is True and m["sealed"] is True, "seal")
        check((r["seed"], r["g"], r["arm"]) == (seed, g, arm), "assignment")
        if arm not in ("A", "D"):
            continue
        check(m["errors"] == 0, "source rejection")
        truth = dict(zip(BLADES, Random(seed).sample(DIES, 4)))
        if g == 0:
            start, blocked = dict.fromkeys(BLADES + DIES, "x"), ""
        else:
            prior, pos0, closed0, new = parents[seed]
            lock = locks[g][seed]
            check((lock["g"], lock["parent"]) == (g, prior), "parent")
            check(new == set(lock["fresh"]) and lock["before"] == read(pos0, truth), "before")
            pool = options(pos0, new, truth)
            first = min(pool, key=lambda a: (a["fresh_left"], ties(a)))
            check(first["cut"] == lock["D"] and first["decoded"] == lock["after_D"], "lock")
            start = first["pos"]
            blocked = "".join(sorted(closed0 + first["cut"]))
        begin = read(start, truth)
        actual = replay(m["calls"], start, blocked)
        check(actual["legal"] and actual["position"] == r["world"]["pos"], "original")
        end = read(actual["position"], truth)
        check(begin == r["start"] and end == r["end"] and blocked == r["world"]["closed"], "state")
        check(actual["rush"] == r["rush"] and actual["trials"] == r["trials"], "early actions")
        built = set(end["right"]) - set(begin["right"])
        check(built == set(r["new"]) and built.intersection(m["calls"][-1][1:]), "support")
        parents[seed] = idx, actual["position"], blocked, built
        if not g:
            continue
        old = set(lock["before"]["right"]) - new
        kept, = begin["right"]
        equal = [v for v in pool if physical(v) == physical(first)]
        forward = min(v["fresh_left"] for v in pool)
        # 用最低新残留数先比较所有最少关台方案，不先看台名。
        allowed = [v for v in pool if v["fresh_left"] == forward]
        reverse = min(equal, key=lambda a: (-a["fresh_left"], ties(a)))
        entry = dict(seed=seed, stage=g, parent=prior, slot=idx, older=sorted(old),
                     original=first["cut"], kept=kept, eligible=len(pool), equal=len(equal),
                     best=[v["cut"] for v in allowed], forced=all(v["decoded"]["right"] == [kept] for v in allowed),
                     reverse=reverse["cut"], damage=list(physical(first)), branches=[])
        for v in equal:
            pair, = v["decoded"]["right"]
            branch = dict(cut=v["cut"], kept=pair, old_removed=bool(old and pair not in old),
                          picked=actual["rush"][RUSH[g].index(pair[1])] == pair[0],
                          measured=pair[0] in actual["trials"])
            entry["branches"].append(branch)
            if not g >= 2 or v["cut"] == first["cut"]:
                continue
            blocked2 = "".join(sorted(closed0 + v["cut"]))
            route = replay(m["calls"], v["pos"], blocked2)
            branch["legal"] = route["legal"]
            if not route["legal"]:
                branch.update(reason=route["reason"], at=route["at"])
                continue
            result = read(route["position"], truth)
            same = route["position"] == actual["position"]
            regained = old.intersection(result["right"]) - set(v["decoded"]["right"])
            branch.update(passed=result["usable"], four=result["h"] == 4, right=result["right"],
                          same_positions=same, same_world=same and blocked == blocked2,
                          repaired_old=bool(regained),
                          newly_colocated=any(route["position"][a] == route["position"][b] != "x"
                                              and a in route["touches"] and b in route["touches"]
                                              for a, b in regained))
        audit.append(entry)
    later = [r for r in audit if r["stage"] > 1]
    alt = [v for r in later for v in r["branches"] if v["old_removed"]]
    done = [v for v in alt if v["legal"]]
    actual = [v for r in later for v in r["branches"] if v["cut"] == r["original"]]
    opp = [v for r in later for v in r["branches"] if v["cut"] == r["reverse"]]
    def count(items, *fields):
        return {k: sum(bool(x.get(k)) for x in items) for k in fields}
    tally = dict(episodes=len(audit), later=len(later), forced=sum(r["forced"] for r in later),
                 alternatives=sum(any(v["old_removed"] for v in r["branches"]) for r in later),
                 core=count(actual, "picked", "measured"),
                 reversed=count(opp, "old_removed", "legal", "repaired_old", "picked", "measured"),
                 equivalent=len(alt), legal=len(done), illegal=dict(Counter(v["reason"] for v in alt if not v["legal"])),
                 swapped=count(alt, "picked", "measured"),
                 effects=count(done, "passed", "four", "same_positions", "same_world",
                               "repaired_old", "newly_colocated"))
    return dict(sources=sources, totals=tally, rows=audit)


if __name__ == "__main__":
    report = measure()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        check(len(sys.argv) == 1, "usage: keep.py [--emit]")
        saved = json.loads((ROOT / "keep.json").read_text())
        check(json.dumps(saved, sort_keys=True) == json.dumps(report, sort_keys=True), "changed result or source")
        print("Verified", report["totals"])
