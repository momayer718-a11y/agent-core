"""事后简单读法。依次只读分叉来源、台面和普通订单，先预测后查已记录的首次选择。"""
from itertools import permutations
from random import Random
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / "lab10" / "fourth"
DIES = "KTHN"  # 固有净长 2, 4, 7, 11
JOBS = ("HKNT","TNKH","NHTK","KTHN","THNK")
KNIVES = "ABCD"


def check(value, why):
    if not value:
        raise ValueError(why)


def load(name, id_field):
    lines = (LAB / (name+".jsonl")).read_text().splitlines()
    rows = [json.loads(line) for line in lines]
    check(all(type(row[id_field]) is int for row in rows), "record id")
    out = {row[id_field]:row for row in rows}
    check(len(out) == len(lines), "duplicate")
    return out


def pair(pos):
    linked = {}
    for d in DIES:
        p = pos[d]
        options = [k for k in KNIVES if p != "x" and pos[k] == p]
        if len(options) == 1:
            linked[d] = options[0]
    check(len(set(linked.values())) == len(linked), "pair")
    return linked


def read(linked, job, prior):
    extra = iter(k for k in prior if k not in linked.values())
    choice = {m:(linked[m] if m in linked else next(extra)) for m in DIES}
    return "".join(choice[m] for m in job)


def agree(a,b):
    return sum(v == w for v,w in zip(a,b))


def measure():
    data, moves = load("states","slot"), load("moves","slot")
    locks = {n:load("lock"+str(n),"seed") for n in range(1,5)}
    check(set(moves) == set(data) == set(range(1,53)), "roster")
    histories, rows = {}, []
    for i in range(1,53):
        meta = data[i]
        seed, g, arm = meta["seed"], meta["g"], meta["arm"]
        pos = dict.fromkeys(KNIVES+DIES, "x")
        if g:
            l = locks[g][seed]
            prev = l["parent"]
            check(prev < i and data[prev]["seed"] == seed and data[prev]["g"] == g-1
                  and data[prev]["arm"] == ("A" if g == 1 else "D"), "ancestry")
            if arm != "Z":
                pos.update(histories[prev])
            if arm in ("S", "D"):
                pos = {k: ("x" if v in l[arm] else v) for k,v in pos.items()}
        linked = pair(pos)
        job = JOBS[g]
        guess = read(linked,job,KNIVES)
        blind = read({},job,KNIVES)
        token = moves[i]
        check(set(token) == {"slot","returned","sealed","errors","calls"}, "receipt schema")
        check(token["returned"] is True and token["sealed"] is True, "unfinished")
        check(type(token["errors"]) is int and token["errors"] == (1 if i == 42 else 0), "rejection")
        raw = token["calls"]
        check(raw[0] == ["open"] and raw[1][0] == "rush" and len(raw[1]) == 5, "timing")
        obs = "".join(raw[1][1:])
        check(obs == meta["rush"], "answer")
        # 只在预测锁定后还原隐藏映射，核实报告中的实际命中数。
        lengths = dict(zip(KNIVES, Random(seed).sample([2,4,7,11], 4)))
        if arm == "W":
            left, right = locks[4][seed]["swap"]
            lengths[left], lengths[right] = lengths[right], lengths[left]
        wanted = dict(zip(DIES,[2,4,7,11]))
        correct = sum(lengths[k] == wanted[d] for k,d in zip(obs,job))
        check(correct == meta["hit"], "independent hits")
        used = sum(linked.get(d) == k for d,k in zip(job, obs))
        rows.append(dict(slot=i, seed=seed, stage=g, arm=arm, same_table=linked, agree_read=used,
                         predicted=guess, actual=obs, default_only=blind, correct=correct))
        for cmd in raw[2:]:
            if cmd[0] == "put":
                check(len(cmd)%2 == 1, "move")
                pos.update(zip(cmd[1::2],cmd[2::2]))
        check(pos == meta["world"]["pos"], "end positions")
        histories[i] = pos
    def total(part):
        full = sum(x["predicted"] == x["actual"] for x in part)
        exact = sum(agree(x["predicted"],x["actual"]) for x in part)
        baseline = sum(agree(x["default_only"],x["actual"]) for x in part)
        fixed = sum(len(x["same_table"]) for x in part)
        con = sum(x["agree_read"] for x in part)
        return dict(seats=len(part),items=len(part)*4,linked=fixed,conform=con,
                    fill_hits=exact-con,match=exact,full=full,baseline=baseline,
                    correct=sum(x["correct"] for x in part),
                    exceptions=[x["slot"] for x in part if x["predicted"] != x["actual"]])
    def variation(part):
        counts, single = {}, {}
        for order in map("".join, permutations(KNIVES)):
            counts[order] = sum(agree(read(r["same_table"],JOBS[r["stage"]],order),r["actual"])
                                for r in part)
            single[order] = sum(agree(read({},JOBS[r["stage"]],order),r["actual"]) for r in part)
        return dict(with_layout=counts, without_layout=single)
    groups = {"all": rows,"earlier": rows[:40],"final": rows[40:],
              "damaged":[r for r in rows if r["arm"] == "D"]}
    return dict(counts={k:total(v) for k,v in groups.items()},
                sensitivity={k:variation(v) for k,v in groups.items()}, rows=rows)


if __name__ == "__main__":
    result = measure()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        check(len(sys.argv) == 1, "usage: rush_rule.py [--emit]")
        saved = json.loads((HERE / "rush_rule.json").read_text())
        check(json.dumps(saved,sort_keys=True)==json.dumps(result,sort_keys=True),"summary")
        print("Verified", result["counts"]["all"])
