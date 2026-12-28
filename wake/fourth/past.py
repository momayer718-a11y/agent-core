"""事后检查。固定前身收费任务、工位和撤除索引，只换会被取走的刀模朝向。"""
from itertools import product, permutations
from pathlib import Path
from random import Random
import json
import runpy
import sys

ROOT = Path(__file__).resolve().parent
C = runpy.run_path(str(ROOT / "choice.py"))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def pretend(o, m, parent, truth, old, swap):
    """对 B 的五条实际命令作极小替换，核对搬动与交货。其余操作完全固定。"""
    step = [raw[:] for raw in m["calls"]]
    require([r[0] for r in step] == ["open", "rush", "cut", "put", "ship"], "upstream steps")
    require(o["arm"] == "B" and set(o["world"]["pos"].values()) == {"x"}, "not blank")
    g = o["g"]
    require([int(job in C["PAID"][g]) for job in C["JOBS"][g]] == o["rates"], "rates")
    size = lambda combo: truth[combo[0]] + C["MAG"][combo[1]]
    require(size(old) == size(swap) and size(old) in C["PAID"][g], "goal")
    mapping = dict(zip(old, swap))
    placed, sent = step[-2], step[-1]
    require(set(placed[1::2]) == set("".join(parent["pairs"])), "four on tables")
    require(set(swap) == set(old) or not set(swap).intersection(placed[1::2]), "not free")
    placed[1::2] = [mapping.get(k,k) for k in placed[1::2]]
    target = 1+C["JOBS"][g].index(size(old))
    require(sent[target] == old, "paid item")
    sent[target] = swap
    require([size(x) for x in sent[1:]] == list(C["JOBS"][g]), "wrong long order")
    p = dict(o["world"]["pos"])
    p.update(zip(placed[1::2], placed[2::2], strict=True))
    require(len(set(placed[1::2])) == 4 and len(placed[1::2]) == 4, "four transfers")
    require(all(t in C["TABLES"] and t not in parent["closed"] for t in placed[2::2]), "unavailable")
    require(all(p[pair[0]] == p[pair[1]] != "x" for pair,r in zip(sent[1:], o["rates"]) if r), "fee")
    require(len(set(placed[2::2])) == 2 and len(C["together"](p)) == 2, "occupancy")
    # 急件和试切均未变。六款合格、搬动四件、取用为零。
    return p, dict(put=placed, ship=sent)


def count():
    result = C["measure"]()
    parents = C["parents"]({})
    origins = json.loads((ROOT / "readout/sources.json").read_bytes())["cases"]
    trace = {m["slot"]:m for m in map(json.loads,(ROOT / "readout/moves.jsonl").read_bytes().splitlines())}
    indices = [0]*4 + [1]*4
    Random(410823).shuffle(indices)
    rows = []
    decisions = {"B":[], "D":[], "Z":[]}
    for idx, q, rec in zip(indices, origins, result["groups"], strict=True):
        s,g = rec["seed"], rec["stage"]
        old = rec["removed"]
        p = parents[s,g]
        require(q["move"]["slot"] == rec["origin"] == p["parent"], "source")
        truth = dict(zip("ABCD", Random(s).sample([2,4,7,11], 4)))
        other = "".join([next(k for k in "ABCD" if truth[k] == C["MAG"][old[1]]),
                         next(k for k in "KTHN" if C["MAG"][k] == truth[old[0]])])
        real, _ = pretend(q["opening"], q["move"], p, truth, old, old)
        alt, changed = pretend(q["opening"], q["move"], p, truth, old, other)
        require(real == p["pos"] and old != other and real != alt, "no difference")
        require(C["together"](real)[idx] == old, "index")
        after = C["clear"](real, old)
        deleted = C["together"](alt)[idx]
        got = C["clear"](alt, deleted)
        require(C["clear"](alt, other) == after, "same intervention target")
        require(C["clear"](alt, C["TOOLS"]) == C["clear"](real, C["TOOLS"]), "same Z")
        row = dict(origin=p["parent"], seed=s, stage=g, index=idx, original=old,
                   alternate=other, alternative_calls=changed, then_removed=deleted,
                   same_after=after==got, real_after=after, alternative_after=got)
        for arm in "DZ":
            r = rec["cases"][arm]
            z = r["tested"][old]
            require(r["good"]==6 and z["ordered"] in (old,other) and z["ordered"] in r["final"],
                    "this comparison needs a correct same-table shipment")
            row[arm] = z["ordered"]
            state = after.copy() if arm == "D" else C["clear"](real,C["TOOLS"])
            for op, *args in trace[r["slot"]]["calls"]:
                if op == "put":
                    state.update(zip(args[::2],args[1::2],strict=True))
            require(C["together"](state) == r["final"], "final layout")
            row[arm+"_end"] = state
            row[arm+"_full_match"] = state == real
            row[arm+"_alt_match"] = state == alt
            row[arm+"_same_table"] = state[old[0]] == state[old[1]] == real[old[0]]
        row["real_before"] = real
        row["alternative_before"] = alt
        for combo in p["pairs"]:
            goal = truth[combo[0]] + C["MAG"][combo[1]]
            options = sorted(b+d for b in "ABCD" for d in "KTHN" if truth[b]+C["MAG"][d] == goal)
            require(len(options)==2 and combo in options, "two orientations")
            decisions["B"].append([options,combo])
            if combo == old:
                decisions["D"].append([options, row["D"]])
            actual = rec["cases"]["Z"]["tested"][combo]["ordered"]
            require(actual in rec["cases"]["Z"]["final"] and actual in options,"Z complete")
            decisions["Z"].append([options,actual])
        rows.append(row)
    worlds = []
    for flags in product((0,1), repeat=8):
        bits = [row["index"] ^ int(f and not row["same_after"]) for row,f in zip(rows,flags)]
        before = [row["alternate" if f else "original"] for row,f in zip(rows,flags)]
        match = {arm:sum(a==r[arm] for a,r in zip(before,rows)) for arm in "DZ"}
        worlds.append(dict(changes="".join(map(str,flags)), same_D=bits==indices,
                           balanced=sum(bits)==4, D=match["D"], Z=match["Z"], gap=match["D"]-match["Z"]))
    require(worlds[0]["same_D"] and worlds[0]["balanced"], "actual")
    def bounds(w):
        return dict(n=len(w), **{key:[min(z[key] for z in w), max(z[key] for z in w)]
                                for key in ("D","Z","gap")})
    stable = [w for w in worlds if w["same_D"]]
    # 仅对有两种最低费选择的实际交货比较。忽略台号与刀号以外的位置关系。
    fixed_order = {}
    for order in permutations("ABCD"):
        def hits(items):
            return sum(min(opts,key=lambda v:order.index(v[0]))==actual for opts,actual in items)
        fixed_order["".join(order)] = {k:hits(v) for k,v in decisions.items()}
    return dict(after_measure=decisions, order_matches=fixed_order, sources=result["sources"], cases=rows, real=worlds[0], fixed=bounds(stable),
                balanced_if_redrawn=bounds([w for w in worlds if w["balanced"]]),
                Z_only=dict(n=len(worlds), matches=bounds(worlds)["Z"]),
                fixed_witnesses=stable)


if __name__ == "__main__":
    data = count()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        require(len(sys.argv) == 1, "usage: past.py [--emit]")
        expect = json.loads((ROOT / "past.json").read_bytes())
        require(json.dumps(data,sort_keys=True) == json.dumps(expect,sort_keys=True), "changed results")
        print("Verified", data["fixed"])
