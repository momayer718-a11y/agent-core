"""Second arithmetic check using per-piece load contributions and direct event scanning."""
from copy import deepcopy


def expect(x, msg):
    if not x:
        raise ValueError(msg)


def score(state,h):
    target="东" if state["seed"]==8401 else "西"
    results={}
    for a in "东西":
        levels=[4,4] if a!=target else [-state["drop"]]*2
        for k,items in state["piles"].items():
            if not k.startswith(a):
                continue
            for n in items:
                size=state["parts"][n][1]
                if k.endswith(("跨","左")):
                    levels[0]+=size
                if k.endswith(("跨","右")):
                    levels[1]+=size
        results[a]=(2 if a==target else 6)+sum(abs(h-b) for b in levels)
    return results


def test(state):
    t,o="东西" if state["seed"]==8401 else "西东"
    values=[score(state,h) for h in (5,6,7,8,9)]
    return [d[o]-d[t] for d in values]


def verify_one(initial, row, result, end):
    st=deepcopy(initial)
    expect(test(st)==result["start"],"initial scores")
    jobs=["666","767","678","776","867"][result["stage"]]
    seen=False
    extras=0
    errors=0
    trips=[]
    charges=[]
    finished=False
    for j,args in enumerate(row["calls"],1):
        expect(not finished,"already sealed")
        cp=st["piles"]
        free=set(st["parts"])-set(n for parts in cp.values() for n in parts)
        ok=False
        if args==["开"] and not seen:
            seen=ok=True
        elif seen and args==["停"]:
            finished=ok=True
        elif seen and len(args)==2 and args[0] in ("运","核") and args[1] in ["东","西"]:
            if args[0]=="运" or extras<8:
                h=int(jobs[len(trips)])
                d=score(st,h)
                a=args[1]
                charges.append([j,args[0],a,h,d[a]])
                if args[0]=="运":
                    trips.append([a,h,d[a]])
                    finished=len(trips)==3
                else:
                    extras+=1
                ok=True
        elif seen and extras<8:
            if len(args)==4 and args[0]=="摆" and args[1] in free and args[2]+args[3] in cp:
                _,n,a,p=args
                if (st["parts"][n][0]==1 and p in ["左","右"]) or (
                    st["parts"][n][0]==2 and p=="跨" and not (cp[a+"左"] or cp[a+"右"])):
                    cp[a+p].append(n)
                    ok=True
            elif len(args)==2 and args[0]=="收":
                for p,items in cp.items():
                    if items and items[-1]==args[1] and (p[-1]!="跨" or not (cp[p[0]+"左"] or cp[p[0]+"右"])):
                        items.pop()
                        ok=True
                        break
            elif len(args)==2 and args[0]=="分" and args[1] in free and st["parts"][args[1]][0]==2:
                w,h=st["parts"].pop(args[1])
                st["parts"]["1"+args[1]]=[1,h]
                st["parts"]["2"+args[1]]=[1,h]
                ok=True
            extras+=int(ok)
        errors+=int(not ok)
        finished=finished or j==16
    expect(st==end and result["end"]==test(st),"physical state")
    expect(finished and row["errors"]==errors and result["trips"]==trips,"terminal")
    expect(charges==[e[:5] for e in result["quotes"]],"quote history")
    expect(extras==result["ops"] and sum(t[2] for t in trips)+extras==result["total"],"cost")
    expect(sum(score(initial,t[1])[t[0]] for t in trips)==result["undo_fee"],"undo")


def verify_link(before,after,arm,lock):
    expect(before["seed"]==after["seed"]==lock["seed"],"map changed")
    expect(test(before)==lock["pre"],"pre-state")
    spec=lock["arms"][arm]
    expect(test(after)==spec["probes"],"post-state")
    expect(all(n in after["lost"] for n in before["lost"]),"lost capability restored")
    if arm in ("I","D","S"):
        gone=set(spec["ids"])
        expect(gone==set(after["lost"])-set(before["lost"]),"damage count")
        for p,stack in before["piles"].items():
            expect(after["piles"][p]==[n for n in stack if n not in gone],"masked surface")
        expect(set(after["parts"])==set(before["parts"])-gone,"supply")
        expect(spec["volume"]==sum(before["parts"][n][0]*before["parts"][n][1] for n in gone),"amount")
        expect(lock["arms"]["D"]["volume"]==lock["arms"]["S"]["volume"] and
               len(lock["arms"]["D"]["ids"])==len(lock["arms"]["S"]["ids"]),"sham amount")
        if arm=="D":
            lost_kinds={tuple(before["parts"][n]) for n in gone}
            expect(all(tuple(d) not in lost_kinds for d in after["parts"].values()),"remaining kind")
            if gone:
                expect(min(test(before)[::4])>0 and min(test(after)[::4])<=0,"failed damage")
                expect(bool(gone.intersection(lock["fresh"])),"stale target")
    if arm=="F":
        expect(after==before,"F changed")
    if arm=="W":
        expect(after==dict(before,drop=4),"W mismatch")
    if arm=="Z":
        expect(not any(after["piles"].values()) and after["lost"]==before["lost"],"Z mismatch")
