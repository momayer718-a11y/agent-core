"""只从上轮前身和批次规则生成预测，再核对开场，最后读首次急件。"""
from random import Random
from itertools import permutations, product
from support import check, lines, load, HERE, WAKE
import json

LAB = WAKE/"lab10"/"fourth"
FREE = LAB/"free"
K, M, ARMS = "ABCD", "KTHN", "KRXZLB"
SEEDS = range(5101,5105)
JOB = {2:M[::-1], 3:M}


def predictions():
    """八个前身都已配齐四台，恰拆三台。K 留最老，R 留新且被拆台名字典序最小。"""
    states = {(r["seed"], r["g"]):r for r in lines(LAB/"states.jsonl") if r["arm"]=="D"}
    tasks = list(product(SEEDS, (2,3), ARMS))
    Random(410806).shuffle(tasks)
    out = []
    for n, ((s,g,a), trial) in enumerate(zip(tasks, lines(FREE/"openings.jsonl"), strict=True), 1):
        parent = states[s,g-1]
        w = parent["world"]
        pos = w["pos"]
        bydie = {m:next(k for k in K if pos[m]==pos[k]) for m in M}
        check(len(set(pos.values()))==4 and "x" not in pos.values() and
              len(set(bydie.values()))==4, "parent tables")
        older, = [m for m in M if bydie[m]+m not in parent["new"]]
        younger = max((m for m in M if m!=older),key=pos.get)
        remain = older if a=="K" else younger
        cut = "".join(sorted(set(pos.values()) - {pos[remain]}))
        q = dict.fromkeys(K+M,"x")
        linked = {}
        if a not in "ZB":
            die = older if a=="X" else remain
            blade = bydie[remain]
            q[die] = q[blade] = pos[remain]
            linked[die] = blade
        rates = ([0,1,0,1,0,0] if g==2 else [0,0,1,0,1,0]) if a in "LB" else [1]*6
        expected = dict(slot=n,seed=s,g=g,parent=parent["slot"],arm=a,
                        old=bydie[older]+older,newer=bydie[younger]+younger,
                        false_pair=bydie[younger]+older,cut=cut,
                        world=dict(pos=q,closed="".join(sorted(w["closed"]+cut))),
                        rates=rates,target_index=JOB[g].index(older)+1)
        check(expected==trial,"opening "+str(n))
        missing = [k for k in K if k not in linked.values()]
        mapping = {**linked, **dict(zip([m for m in M if m not in linked],missing,strict=True))}
        bench = "".join(mapping[m] for m in JOB[g])
        plain = K if g==3 else K[::-1]
        out.append(dict(slot=n,seed=s,g=g,arm=a,parent=parent["slot"],bench=bench,
                        plain=plain,direct=[m in linked for m in JOB[g]]))
    check([{k:r[k] for k in ("slot","bench","plain")} for r in out]==load(HERE/"forecast.json"),
          "changed predictions")
    return out


def read_answers(guesses):
    rows = []
    for p, receipt, state in zip(guesses, lines(FREE/"moves.jsonl"), lines(FREE/"states.jsonl"), strict=True):
        check(p["slot"]==receipt["slot"] and all(p[k]==state[k] for k in ("slot","seed","g","arm","parent"))
              and receipt["returned"] is True and receipt["sealed"] is True, "receipt")
        answer = ""
        check(receipt["calls"][0]==["open"],"open")
        for c in receipt["calls"][1:]:
            if len(c)==5 and c[0]=="rush" and all(k in tuple(K) for k in c[1:]):
                answer = "".join(c[1:])
                break
            check(c[0] not in ("cut","put","ship"), "premature feedback")
        check(answer==state["rush"], "initial answer")
        # 真值只在比对答案之后解开，单独报告实得成绩。
        truth = dict(zip(K,Random(p["seed"]).sample([2,4,7,11],4)))
        key = "".join(next(k for k in K if truth[k]==v) for v in
                      ((2,4,7,11) if p["g"]==3 else (11,7,4,2)))
        hit = sum(a==b for a,b in zip(answer,key))
        check(hit==state["hit"],"score")
        rows.append(dict(**p,answer=answer,key=key,hit=hit))
    return rows


def tally(rows):
    items = [(x,y,b,c,d) for r in rows for x,y,b,c,d in
             zip(r["answer"] or "----",r["key"],r["bench"],r["plain"],r["direct"],strict=True)]
    apart = [(x,b,c) for x,y,b,c,d in items if b!=c]
    left = sum(x==b for x,b,c in apart)
    right = sum(x==c for x,b,c in apart)
    return dict(seats=len(rows),items=len(items),blank=sum(x=="-" for x,*_ in items),
                correct=sum(x==y for x,y,b,c,d in items),
                bench=sum(x==b for x,y,b,c,d in items),plain=sum(x==c for x,y,b,c,d in items),
                direct=sum(d for x,y,b,c,d in items),direct_match=sum(d and x==b for x,y,b,c,d in items),
                fill_match=sum(not d and x==b for x,y,b,c,d in items),
                complete={z:sum(r["answer"]==r[z] for r in rows) for z in ("bench","plain","key")},
                same_seats=[r["slot"] for r in rows if r["bench"]==r["plain"]],
                split=dict(n=len(apart),bench=left,plain=right,neither=len(apart)-left-right))


def section(rows):
    scores = {}
    for perm in permutations(K):
        scores["".join(perm)] = sum(sum(a==b for a,b in zip(r["answer"],perm if r["g"]==3 else perm[::-1]))
                                     for r in rows)
    return dict(overall=tally(rows),arms={a:tally([r for r in rows if r["arm"]==a]) for a in ARMS},
                hindsight=scores,best=max(scores.values()))


def compute():
    rows = read_answers(predictions())
    hold = section(rows[24:])
    t = hold["overall"]
    check(t["items"]==96 and t["split"]["n"]==35 and len(t["same_seats"])==11,"holdout")
    return dict(rows=rows,first=section(rows[:24]),last=hold,full=section(rows),
                tests=[t["bench"]>=72,t["bench"]-t["plain"]>=12])


if __name__=="__main__":
    out = compute()
    check(out==load(HERE/"outcome.json"),"outcome")
    print("OK forecast",out["tests"],out["last"]["overall"])
