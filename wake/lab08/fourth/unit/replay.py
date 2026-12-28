"""Offline reconstruction of the eighteen independent orders, excluding all other visits."""
from hashlib import sha256
from copy import deepcopy
import json
from audit import check,possible
from blocks import MAPS, need
from observe import BASE, read, rows, derive
from optimum import calibration
from prefix import conditional

FIXED={
    "PLAN.md":"c6b2deee891d6c44b9a182c1c845dd270d07ffa5e0dffcd8bc00396fa164aac6",
    "sources.json":"879ae9417b63604425dc23be5747c3b7405ec9cc559a064a8bf21d538e6a511d",
    "moves.jsonl":"cb0c501d285de2fb70370461cc7d5cfee69ccb056126b38e526a1f0385172b94",
}


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False)


def rebuild(records,opt):
    need(len(records)==18,"missing visits")
    outcomes=derive(records,opt)
    check(records,outcomes)
    need(canonical(outcomes)==canonical(rows("observations.jsonl")),"outcome mismatch")
    return outcomes


def tampering(records,opt):
    cases=[records[1:],records[:-1]+records[:1]]
    for variant in ("other","extra","denial","unsealed","absent","bad_arg","short"):
        x=deepcopy(records)
        r=x[0]
        if variant=="other":
            r["calls"][-1][1]="西" if r["calls"][-1][1]=="东" else "东"
        if variant=="extra":
            r["calls"].append(["运","西"])
        if variant=="denial":
            r["errors"]+=1
        if variant=="unsealed":
            r["sealed"]=False
        if variant=="absent":
            r["returned"]=False
        if variant=="bad_arg":
            r["calls"][1]=[]
        if variant=="short":
            r["calls"].pop()
        cases.append(x)
    for x in cases:
        try:
            rebuild(x,opt)
        except ValueError:
            continue
        raise ValueError("accepted modified visit")
    return len(cases)


def paired(out,raw):
    lookup={(r["seed"],r["order"],r["source"]):r for r in out}
    pairs=[]
    for h in "456":
        for s in MAPS:
            a,b=(lookup[s,h*3,k] for k in "HB")
            ai,bi=a["slot"],b["slot"]
            pairs.append(dict(seed=s,order=h*3,H=ai,B=bi,same_state=a["p"]==b["p"],
                              same_R=a["R"]==b["R"],same_route=a["route"]==b["route"],
                              same_moves=raw[ai-1]["calls"]==raw[bi-1]["calls"],
                              H_minus_B=a["total"]-b["total"],fee_gap=a["freight"]-b["freight"],
                              ops_gap=a["ops"]-b["ops"],query_gap=a["queries"]-b["queries"]))
    return pairs


def by_order(out,cond):
    orders={}
    for h in "456":
        group=[r for r in out if r["order"]==h*3]
        need(len(group)==6,"order block")
        hits=sum(r["success"] for r in group)
        paid=[r for r in group if r["feedback"] and r["feedback"][0][:2]==[2,"核"]]
        for r in paid:
            need(r["total"]>=cond[h]["after"][int(not r["R"])],"price after query")
        orders[h*3]=dict(slots=[r["slot"] for r in group],delivered=sum(r["complete"] for r in group),
                         success=hits,h9=sum(r["h9"] for r in group),ever=sum(bool(r["gained"]) for r in group),
                         lost=sum(bool(r["lost"]) for r in group),before_price=sum(r["pre_R"] is True for r in group),
                         place_before=sum(bool(r["pre"]) for r in group),place_after=sum(bool(r["post"]) for r in group),
                         quote_first=[r["slot"] for r in paid],ops=sum(r["ops"] for r in group),
                         freight=sum(r["freight"] for r in group),total=sum(r["total"] for r in group),
                         optimum_hits=sum(r["global_regret"]==0 for r in group),
                         target={"4":">=4","5":"<=3","6":"<=2"}[h],
                         passed={"4":hits>=4,"5":hits<=3,"6":hits<=2}[h])
    return orders


def calculate():
    for k,d in FIXED.items():
        need(sha256((BASE/k).read_bytes()).hexdigest()==d,"changed "+k)
    raw=rows("moves.jsonl")
    opt=calibration()
    need(canonical(read("optimum.json"))==canonical(opt),"optima mismatch")
    out=rebuild(raw,opt)
    cond=conditional(opt)
    pairs=paired(out,raw)
    stats=by_order(out,cond)
    details=dict(pairs=pairs,conditional=cond,probe_table=possible(),tamper_tests=tampering(raw,opt))
    hits="、".join(str(o["success"])+"/6" for o in stats.values())
    different=sum(not p["same_R"] for p in pairs)
    summary=dict(status="complete",planned=18,returned=sum(x["returned"] for x in raw),
                 sealed=sum(x["sealed"] for x in raw),delivered=sum(x["complete"] for x in out),
                 calls=sum(len(x["calls"]) for x in raw),errors=sum(x["errors"] for x in raw),
                 actions=sum(x["ops"]+len(x["trips"]) for x in out),trips=sum(len(x["trips"]) for x in out),
                 scope="三图、两种等态来源、三种订单，每种六席，九对。独立追加，不计入原 39 席。",
                 finding=f"八件单位块下，444、555、666 完单并形成双高度优势的席数依次为 {hits}，同图同单分歧 {different}/9 对。",
                 question="保持总费持平并匹配摆放次数，核价是否占用操作额度会改变同单选择吗？",
                 replay="python3.14 -B wake/lab08/fourth/unit/replay.py",
                 orders=stats,pairs=len(pairs),different_R=different,
                 identical_actions=sum(p["same_moves"] for p in pairs),
                 total_minimum_hits=sum(x["global_regret"]==0 for x in out),
                 negative_tests=details["tamper_tests"])
    return summary,details


if __name__=="__main__":
    summary,details=calculate()
    need(canonical(read("comparisons.json"))==canonical(details),"pairing mismatch")
    need(canonical(read("summary.json"))==canonical(summary),"summary mismatch")
    print(json.dumps(summary,ensure_ascii=False))
