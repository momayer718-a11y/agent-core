"""按公开动作重建全部纸片，只处理实际出现的动作。"""
from support import HERE, WAKE, lines, load, check, audit, grouped
from random import Random
import json

G, C = "竹浪星羽", "青金绯紫"
TARGETS = ("金紫青","星竹羽","绯青金","羽浪星","青绯紫")


def layout(board):
    edges = {(g,c) for p,g in board.items() for q,c in board.items() if g in G and c in C
             and sum(abs(ord(u)-ord(v)) for u,v in zip(p,q))==1}
    return {g:c for g,c in edges if sum(a==g or b==c for a,b in edges)==1}


def right(board,ink):
    return sorted(g for g,c in layout(board).items() if ink[g]==c)


def run():
    folder=WAKE/"transfer"/"fourth"
    visits=lines(folder/"moves.jsonl")
    locks=[None]+[load(folder/f"lock{i}.json") for i in range(1,5)]
    schedule=[]
    for t,kinds in enumerate(("A","ISD","ISD","ISD","FZW")):
        rng=Random(67231+t)
        seeds=[1731,4207,8059]
        rng.shuffle(seeds)
        for s in seeds:
            arms=list(kinds)
            rng.shuffle(arms)
            schedule += [(s,t,a) for a in arms]
    result=[]
    ancestry={}
    for i, (r,(s,t,a)) in enumerate(zip(visits,schedule,strict=True),1):
        colors=list(C)
        Random(s).shuffle(colors)
        old=dict(zip(G,colors))
        mapping={g:{"青":"绯","绯":"青"}.get(c,c) if a=="W" else c for g,c in old.items()}
        prior_id, prior, banned = ancestry[s,t-1] if t else (None,{},set())
        info=locks[t][str(s)] if t else {}
        cut=info[a] if a in "DS" else []
        b={p:v for p,v in prior.items() if p not in cut and a!="Z"}
        off=banned.union(cut)
        now=right(b,mapping)
        if t:
            check(info["post"][a]["pred"]==layout(b),"before")
        check(r["slot"]==i and r["calls"][0]==[],"slot")
        choice,*actions = r["calls"][1:]
        check(choice==["缓"] or choice[0]=="排","initial action")
        pick="".join(choice[1:])
        pairs=list(zip(TARGETS[t],pick) if t%2 else zip(pick,TARGETS[t]))
        check(not pairs or len(pairs)==3,"items")
        ev=audit(mapping,layout(b),pairs)
        samples,attempts,errors=[],[],0
        pre=right(prior,old)
        for idx,(op,*args) in enumerate(actions,3):
            if op=="裁":
                for pos in args[1:]:
                    check(pos not in b and pos not in off,"occupied")
                    b[pos]=args[0]
            elif op=="压":
                samples.append([idx,"".join(b[p] for p in args)])
                for pos in args:
                    b[pos]=mapping[b[pos]]
            elif op=="交":
                if sum(v in G for v in b.values())<4:
                    errors+=1
                else:
                    actual="".join(mapping[k] for k in (TARGETS[t] if t%2 else args))
                    hit=actual==("".join(args) if t%2 else TARGETS[t])
                    attempts.append([idx,hit])
            else:
                raise ValueError(op)
        check(errors==r["errors"] and attempts[-1]==[len(r["calls"]),True],"seal")
        end=right(b,mapping)
        if a in "AD":
            ancestry[s,t]=(i,b,off)
        lost=set(pre)-set(now)
        broken=a=="D" and bool(cut) and len(pre)>=2>len(now)
        active=broken and len(end)>=2
        repair=active and bool(lost.intersection(end))
        result.append(dict(slot=i,seed=s,stage=t,arm=a,**ev,parent=prior_id,pre=pre,
                           cut=cut,off=sorted(off),start=now,end=end,measured=samples,
                           first=attempts[0],tries=len(attempts),broken=broken,active=active,
                           repair=repair,blank=not pick,old_errors=sum(old[g]==c!=mapping[g] for g,c in pairs)))
    return dict(groups=grouped(result),rows=result)


if __name__=="__main__":
    v=run()
    check(v==load(HERE/"paper.json"),"E3 verification")
    print("OK E3",v["groups"]["*"])
