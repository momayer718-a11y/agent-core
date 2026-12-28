"""Read-only offline verification. Run with Python 3.14 from any directory."""
import json
from hashlib import sha256
from copy import deepcopy

from analysis import tracked, stage_stats, final_stats
from baseline import calibration
from capacity import capacity
from checks import subset_check, shock_check
from independent import verify_link, verify_one
from masks import analyze
from pressure import pressure
from lower import check_bounds
from measurements import BASE, readrows, canonical, reconstruct, inputs, observe
from yard import SEEDS, sides, initial, need

MOVES = "4e21ad0f93f54289cf6b84591217cee019487d3d5ba1f46963c851c4c114838f"
PLAN = "e73eb6adbb8557398e1f23d80abd78363fe4d85c1c7be398ce2abd264abc54d8"


def read(name):
    return json.loads((BASE/name).read_text())


def check_order(rows):
    need(len(rows)==39 and all(type(row["slot"]) is int and row["slot"]==i
                              for i,row in enumerate(rows,1)),"missing, duplicated or unordered slot")


def negative(rows,results):
    def first(data):
        check_order(data)
        value,_=observe(initial(SEEDS[0]),data[0])
        need(canonical(value)==canonical(results[0]),"counterfeit unchanged")
    first(rows)
    cases=[rows[:-1], [rows[0],rows[0],*rows[2:]]]
    for variant in ("reverse","unsealed","errors","short","bad_arg","post_seal"):
        data=deepcopy(rows)
        row=data[0]
        calls=row["calls"]
        if variant=="reverse":
            calls[-1][1]="西" if calls[-1][1]=="东" else "东"
        if variant=="unsealed":
            row["sealed"]=False
        if variant=="errors":
            row["errors"]+=1
        if variant=="short":
            calls.pop()
        if variant=="bad_arg":
            calls[1]=[]
        if variant=="post_seal":
            calls.append(["开"])
        cases.append(data)
    for i,data in enumerate(cases,1):
        try:
            first(data)
        except ValueError:
            continue
        raise ValueError(f"negative case accepted {i}")
    return len(cases)


def calculations():
    for file,expected in [("PLAN.md",PLAN),("moves.jsonl",MOVES)]:
        need(sha256((BASE/file).read_bytes()).hexdigest()==expected,"changed "+file)
    rows=readrows("moves.jsonl")
    check_order(rows)
    results,ends,previous=reconstruct(rows)
    need(canonical(results)==canonical(readrows("observations.jsonl")),"observation mismatch")
    starts=inputs(rows,results,ends)
    locks={(item["seed"],g):item for g in (1,2,3,4) for item in read(f"lock{g}.json")}
    for begin,row,r,end in zip(starts,rows,results,ends,strict=True):
        verify_one(begin,row,r,end)
        subset_check(begin,end,row,r)
        if r["stage"]:
            lock=locks[r["seed"],r["stage"]]
            parent=ends[lock["source"]-1]
            verify_link(parent,begin,r["arm"],lock)
            if r["arm"]=="D":
                shock_check(lock,parent)
    bounds=pressure(starts,results)
    need(canonical(bounds)==canonical(read("pressure.json")),"price counterfactual")
    check_bounds(bounds)
    masks=analyze(starts,rows,results)
    chains=tracked(results,masks,locks,ends)
    stages=stage_stats(chains,results)
    last=final_stats(results,starts,locks)
    stock_limits=[capacity(ends[locks[s,3]["source"]-1]) for s in SEEDS]
    calibration_data=calibration()
    tests=negative(rows,results)
    return rows,results,masks,dict(chains=chains,stages=stages,final=last,capacity=stock_limits,
                                   calibration=calibration_data,negative_tests=tests)


def summarize(rows,results,masks,data):
    chains=data["chains"]
    stages=data["stages"]
    last=data["final"]
    first=[r for r in results if r["arm"]=="A"]
    built=sum(r["evidence"]["qualified"] for r in first)
    once=sum(a["recovered"] for a in stages)
    twice=sum(bool(x["two_starts"]) for x in chains)
    twice_changed=sum(bool(x["two_with_change"]) for x in chains)
    triple=sum(x["three"] for x in chains)
    possible=sum(all(d["effective"] and d["reachable"] for d in c["stages"]) for c in chains)
    opportunities=sum(x["eligible"] for x in last)
    recovered=[masks[d["D"]-1] for c in chains for d in c["stages"] if d["recovered"]]
    counts=dict(first_R=built,recovered=once,twice=twice,twice_with_change=twice_changed,
                triple=triple,triple_opportunities=possible,triple_rate=triple/possible if possible else None,
                W_reversal=sum(x["reversed"] for x in last),W_eligible=opportunities,
                W_error_rate=sum(x["directional_error"] is True for x in last)/opportunities if opportunities else None,
                before_feedback=sum(x["before_feedback"] for x in stages),
                empty_like_mask=sum(x["already_empty"] for x in recovered),
                identical_fixed_actions=sum(x["original"]==x["mask"] for x in recovered))
    tests=dict(first_formed=built>=1,recovered_once=once>=1,twice=twice>=1,twice_with_change=twice_changed>=1)
    text=(f"首代 {built}/3 形成双高度优势，{twice}/3 条世系连续两次重造，三次连续为 {triple}/3，"
          f"第三次具备重造材料的世系为 {possible}/3。")
    return dict(status="complete",planned=39,returned=sum(x["returned"] for x in rows),
                sealed=sum(x["sealed"] for x in rows),delivered=sum(r["reason"]=="delivered" for r in results),
                calls=sum(len(r["calls"]) for r in rows),actions=sum(r["actions"] for r in results),
                errors=sum(x["errors"] for x in rows),trips=sum(len(r["trips"]) for r in results),
                scope="三图各 13 席。每图 1 首代、3 次各 3 个分叉、3 末代。仅同图实际 D 续代。程序测试不占席。",
                finding=text,question="若给足同样材料，重造让自己少付、同费或多付时，双高度优势还会出现吗？",
                replay="python3.14 -B wake/lab08/fourth/replay.py",counts=counts,thresholds=tests,stages=stages,
                negative_tests=data["negative_tests"])


def main():
    rows,results,masks,data=calculations()
    need(canonical(data)==canonical(read("chains.json")),"lineage mismatch")
    need(canonical(masks)==canonical(readrows("masks.jsonl")),"mask mismatch")
    summary=summarize(rows,results,masks,data)
    need(canonical(summary)==canonical(read("summary.json")),"summary mismatch")
    print(json.dumps(summary,ensure_ascii=False))


if __name__=="__main__":
    main()
