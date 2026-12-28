"""接手前九席之后的问题。只看可见台面、刀号和当下订单，三种规则都不读取实际刀长。"""
from itertools import permutations
from model import HERE,RUSH,JOBS,read,lines,check

MOLDS={"K":2,"T":4,"H":7,"N":11}
RULES=("plain","equal","partner")


def predict(row,mode,order):
    desired={v for v,_ in JOBS[row["g"]] if v not in (4,8,14,22)}
    placed={}
    if mode!="plain":
        pos=row["world"]["pos"]
        for k in "ABCD":
            if pos[k]=="x":
                continue
            for d in MOLDS:
                if pos[k]==pos[d]:
                    n=MOLDS[d]
                    if mode=="partner":
                        n,=[u for u in RUSH if u+n in desired]
                    check(n not in placed and k not in placed.values(),"assignment")
                    placed[n]=k
    spare=iter(k for k in order if k not in placed.values())
    for n in sorted(RUSH):
        if n not in placed:
            placed[n]=next(spare)
    return "".join(placed[n] for n in RUSH)


def stats(rows):
    # 先构造所有答案，再逐项跟匿名选择比。空白占四格且不算吻合。
    modes={}
    for rule in RULES:
        by_order={}
        for seq in permutations("ABCD"):
            order="".join(seq)
            guesses=[predict(o,rule,order) for o,_ in rows]
            hits=[sum(x==y for x,y in zip(a,b,strict=True)) for a,(_,b) in zip(guesses,rows,strict=True)]
            by_order[order]=dict(hits=sum(hits),full=hits.count(4))
        scores=[u["hits"] for u in by_order.values()]
        modes[rule]=dict(standard=by_order["ABCD"],worst=min(scores),best=max(scores),orders=by_order)
    selected=[]
    split={"n":0,"equal":0,"partner":0,"neither":0}
    unexplained=0
    for o,choice in rows:
        p,e,c=[predict(o,name,"ABCD") for name in RULES]
        for w,x,y,z in zip(choice,p,e,c,strict=True):
            if w not in (x,y,z):
                unexplained+=1
            if y!=z:
                split["n"]+=1
                split["equal" if w==y else "partner" if w==z else "neither"]+=1
        selected.append(dict(slot=o["slot"],plain=p,equal=e,partner=c,action=choice))
    return dict(n=len(rows),items=4*len(rows),modes=modes,split=split,none=unexplained,rows=selected)


def run():
    pre=read(HERE/"calibration.json")["openings"]
    moves=lines(HERE/"moves.jsonl")
    check(len(moves)==len(pre)==24)
    rows=[]
    for i,(o,m) in enumerate(zip(pre,moves,strict=True),1):
        check(o["slot"]==m["slot"]==i and m["returned"] is True and m["sealed"] is True)
        answer=next(("".join(a[1:]) for a in m["calls"] if len(a)==5 and a[0]=="rush"
                    and set(a[1:])<=set("ABCD")),"----")
        rows.append((o,answer))
    return {name:stats(part) for name,part in [
        ("first",rows[:9]),("remaining",rows[9:]),("all",rows),
        *((a,[(o,c) for o,c in rows if o["arm"]==a]) for a in "HDZ")]}


if __name__=="__main__":
    result=run()
    check(result==read(HERE/"orders.json"),"direction")
    print("OK",result["remaining"]["split"],result["all"]["none"])
