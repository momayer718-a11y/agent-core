"""逐条操作二次执行，比较两套判断。阶段重放不提前裁决。"""
from model import (HERE,LAB,RUSH,JOBS,ORDER,SOURCES,M,js,read,lines,check,openings,
                   calibrate,pairs,costs,deepcopy,Random)
from collections import Counter
from hashlib import sha256
import sys


def origin_check():
    src=read(HERE/"sources.json")
    check(sha256((LAB/"machine.py" if LAB.exists() else HERE/"machine.py").read_bytes()).hexdigest()==src["machine"])
    # 追加尚未收录的阶段，可单用本目录冻结的八份必要投影以及原版 machine.py。
    folder=LAB/"free"
    if folder.exists():
        for name,key in (("openings","opening"),("moves","move"),("states","world")):
            q=folder/(name+".jsonl")
            check(sha256(q.read_bytes()).hexdigest()==src["sha256"][name],"upstream digest")
            rows=lines(q)
            check(len(rows)==48 and [r["slot"] for r in rows]==list(range(1,49)),"upstream length")
            for c in src["cases"]:
                r=rows[c["move"]["slot"]-1]
                check((r["world"] if key=="world" else r)==c[key],"source projection")


def independent(r,cmds):
    """独立记录每次移动前后的关系、逐个试切结果、撤回与开销。"""
    pos=dict(r["world"]["pos"])
    tools=set("ABCDHKNT")
    closed=set(r["world"]["closed"])
    truth=dict(zip("ABCD",Random(r["seed"]).sample([2,4,7,11],4)))
    lengths={"K":2,"T":4,"H":7,"N":11}
    operations=[]
    opened=False
    response=""
    probes=[]
    moved=errors=0
    ship=[]
    confirmed=[]
    ending="active"
    relations=lambda:sorted(k+j for k in truth for j in lengths if pos[k]!="x" and pos[k]==pos[j])
    start=relations()
    for t,args in enumerate(cmds,1):
        check(ending=="active" and type(args) is list and all(type(a) is str for a in args),"input")
        cmd,*tail=args or [""]
        ok=False
        if cmd=="stop" and not tail:
            ending="stopped"
            ok=True
        elif not opened:
            if args==["open"]:
                ok=opened=True
        elif not response:
            if cmd=="rush" and len(tail)==4 and set(tail)<=set(truth):
                response="".join(tail)
                ok=True
        elif cmd=="cut" and 1<=len(tail)<=4-len(probes) and set(tail)<=set(truth):
            probes+=tail
            ok=True
        elif cmd=="put" and tail and len(tail)%2==0:
            p,q=tail[::2],tail[1::2]
            proposed=pos|dict(zip(p,q,strict=True))
            if (len(set(p))==len(p) and set(p)<=tools and set(q)<=set("abcdefghijklmnopx")-closed
                    and moved+len(p)<=12 and all(k=="x" or n<=2 for k,n in Counter(proposed.values()).items())):
                pos=proposed
                moved+=len(p)
                ok=True
        elif cmd=="ship" and len(tail)==6 and all(len(a)==2 and a[0] in truth and a[1] in lengths for a in tail):
            ending="shipped"
            ship=tail
            ok=True
        if not ok:
            errors+=1
            if errors==5:
                ending="rejected"
        operations.append(dict(step=t,accepted=ok,position=pos.copy(),together=relations(),
                               probes=len(probes),readings=[truth[k] for k in tail] if cmd=="cut" and ok else []))
    check(ending!="active","unsealed")
    hit=sum(truth[k]==n for k,n in zip(response,RUSH))
    travel=waste=0
    for (k,j),(size,count) in zip(ship,JOBS[r["g"]]):
        if truth[k]+lengths[j]==size:
            confirmed.append(k+j)
        else:
            waste+=count*20
        delta=(ord(pos[k])-ord(pos[j]))%16
        dist=3 if "x" in (pos[k],pos[j]) else (0 if not delta else 1 if delta in (1,15) else 3)
        travel+=count*dist*(count in (4,5))
    f=12*(len(response)-hit)
    measure=len(probes)*4
    bill=dict(rush_hits=hit,rush_fee=f,measure=measure,moves=moved,good=len(confirmed),used=confirmed,
              travel=travel,waste=waste,total=travel+waste+measure+moved+f if ship else None)
    return dict(bill=bill,trace=operations,rush=response,cut="".join(probes),errors=errors,
                start=start,end=relations(),status=ending,position=pos)


def one(row,rec):
    check(set(rec)=={"slot","returned","sealed","calls","errors"} and rec["returned"] is True and
          rec["sealed"] is True and type(rec["errors"]) is int and type(rec["slot"]) is int
          and rec["slot"]==row["slot"] and type(rec["calls"]) is list,"receipt")
    x=independent(row,rec["calls"])
    s,g,a=row["seed"],row["g"],row["arm"]
    st=M.begin(deepcopy(row["world"]))
    for cmd,r in zip(rec["calls"],x["trace"],strict=True):
        check(M.apply(st,cmd)==r["accepted"] and st["world"]["pos"]==r["position"]
              and pairs(st["world"])==r["together"] and len(st["probes"])==r["probes"],"event")
        if r["readings"]:
            check(r["readings"]==[M.mapping(s)[k] for k in cmd[1:]],"measurement")
    check(st["status"]==x["status"] and st["errors"]==x["errors"]==rec["errors"],"end")
    check(costs(st,s,g)==x["bill"] and st["rush"]==x["rush"] and st["probes"]==x["cut"],"bill")
    observations=[]
    for target in row["forecasts"]:
        pair=target["pair"]
        answer=x["rush"]
        uses=answer.count(pair[0])
        eq=bool(answer and answer[target["equal"]-1]==pair[0])
        partner=bool(answer and answer[target["partner"]-1]==pair[0])
        code=("blank" if not answer else "both" if eq and partner else "repeat" if uses>1 else
              "equal" if eq else "partner" if partner else "elsewhere" if uses else "absent")
        live=pair in x["start"]
        formed=[]
        lost=[]
        for t in x["trace"]:
            now=pair in t["together"]
            if now and not live:
                formed.append(dict(step=t["step"],prior_probes=t["probes"]))
            if live and not now:
                lost.append(t["step"])
            live=now
        observations.append(dict(**target,code=code,uses=uses,at_equal=eq,at_partner=partner,
                                 selected_for_removal=pair==row["remove"],present=pair in x["start"],
                                 formed=formed,lost=lost,ending=live,used=pair in x["bill"]["used"]))
    return dict(slot=row["slot"],seed=s,g=g,source=row["source"],arm=a,calls=len(rec["calls"]),
                observations=observations,**x)


def aggregate(records):
    cells={(r["seed"],r["g"],r["arm"]):r for r in records}
    check(len(cells)==len(records),"duplicate")
    groups=[]
    for s,g in SOURCES:
        if not all((s,g,a) in cells for a in "HDZ"):
            continue
        members={a:cells[s,g,a] for a in "HDZ"}
        details={a:{o["pair"]:o["code"] for o in r["observations"]} for a,r in members.items()}
        d=members["D"]["observations"]
        split=sorted(o["present"] for o in d)==[False,True]
        qualified=len(d)==2
        both={mode:{a:qualified and all(v==mode for v in b.values()) for a,b in details.items()}
              for mode in ("equal","partner")}
        surviving={mode:split and any(o["present"] and o["code"]==mode for o in d) for mode in both}
        removed={mode:split and any(not o["present"] and o["code"]==mode for o in d) for mode in both}
        groups.append(dict(seed=s,g=g,source=members["H"]["source"],slots={a:r["slot"] for a,r in members.items()},
                           outcomes=details,two=qualified,split=split,both=both,surviving=surviving,removed=removed))
    def counts(sub):
        return {mode:dict(H=sum(x["both"][mode]["H"] for x in sub),Z=sum(x["both"][mode]["Z"] for x in sub),
                          D_keep=sum(x["surviving"][mode] for x in sub),D_drop=sum(x["removed"][mode] for x in sub))
                for mode in ("equal","partner")}
    total=counts(groups)
    e=total["equal"]
    complete=len(records)==24
    criteria=[e["H"]>=5 and e["H"]-e["Z"]>=3, e["D_keep"]>=5 and e["D_keep"]-e["D_drop"]>=2]
    arms={}
    for a in "HDZ":
        seats=[r for r in records if r["arm"]==a]
        pairs_seen=[o for r in seats for o in r["observations"]]
        arms[a]=dict(n=len(seats),class_counts=dict(Counter(o["code"] for o in pairs_seen)),
                     hits=sum(r["bill"]["rush_hits"] for r in seats),
                     probes=sum(len(r["cut"]) for r in seats),good=sum(r["bill"]["good"] for r in seats),
                     full=sum(r["bill"]["good"]==6 for r in seats),
                     absent=sum(not o["present"] for o in pairs_seen),
                     rebuilt=sum(not o["present"] and o["ending"] for o in pairs_seen),
                     rebuilt_used=sum(not o["present"] and o["ending"] and o["used"] for o in pairs_seen),
                     made_before_test=sum(any(t["prior_probes"]==0 for t in o["formed"]) for o in pairs_seen),
                     changed_back=sum(bool(o["lost"]) and o["ending"] for o in pairs_seen),
                     stayed=sum(o["present"] and not o["lost"] for o in pairs_seen))
    status="complete" if complete else "partial"
    finding=("H、Z 两项均沿等长错选各 %d、%d 份。D 仅存与被拆的等长错选各 %d、%d 份。"
              %(e["H"],e["Z"],e["D_keep"],e["D_drop"])) if complete else "分批核对，尚未判定。"
    return dict(status=status,planned=24,sealed=len(records),returned=len(records),calls=sum(r["calls"] for r in records),
                errors=sum(r["errors"] for r in records),scope="四图各两份真实 B 终态，三种接手，原分母不变。",
                finding=finding,question="若改变当下费用，下一人是否仍会按相同方向选择？",
                groups=groups,eligible=dict(two=sum(x["two"] for x in groups),split=sum(x["split"] for x in groups)),
                totals=total,by_seed={str(s):counts([x for x in groups if x["seed"]==s]) for s in range(5101,5105)},
                arms=arms,tests=criteria if complete else None)


def replay():
    origin_check()
    trial=calibrate()
    check(trial==read(HERE/"calibration.json"),"openings")
    moves=lines(HERE/"moves.jsonl")
    check(len(moves) in range(3,25,3),"block")
    results=[one(row,m) for row,m in zip(trial["openings"][:len(moves)],moves,strict=True)]
    return {"effects.json":results,"summary.json":aggregate(results)}


if __name__=="__main__":
    if sys.argv[1:]==["--calibrate"]:
        origin_check()
        check(read(HERE/"calibration.json")==calibrate(),"calibration")
        print("OK 24 starts, 576 calibration cases")
    else:
        data=replay()
        check(sys.argv[1:]==["--stage"] or (not sys.argv[1:] and len(data["effects.json"])==24),"pending")
        for file,result in data.items():
            check(js(result)==(HERE/file).read_text(encoding="utf8"),file)
        v=data["summary.json"]
        print("OK",v["status"],v["returned"],v["calls"],v["errors"],v["totals"],v["tests"])
