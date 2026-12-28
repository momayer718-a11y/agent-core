"""Second reconstruction of this completed experiment, using verify.py and no host code.

This deliberately small audit accepts the observed class of trials (loose materials,
one two-paper release and one porcelain release). It fails closed on other designs.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from random import Random
import json
from verify import independent, make, measure, PAPER


def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def remove_color(w, color):
    x=deepcopy(w)
    items=0
    for pile in x["places"].values():
        assert all(len(piece)==1 for piece in pile)
        while color in pile:
            pile.remove(color)
            items+=1
    assert items==3
    x["removed"]="".join(sorted(x["removed"]+color*items))
    return x


def decks(seed):
    rng=Random(seed)
    series=[list(s) for s in ["ABC","abcdefghijklmno","pqrstuvwxy"]]
    for a in series:
        rng.shuffle(a)
    return series


def erase(seed,prev):
    w=make(seed)
    for color in sorted(set(prev["removed"])):
        w=remove_color(w,color)
    assert prev["removed"]==w["removed"]
    return w


def compare(rows,locks):
    seeds=(47,103,229)
    assert len(rows)==39 and len(locks)==12
    total=Counter()
    parents={}
    armbases={}
    lock_pos=0
    i=0
    for gen,arms in enumerate(("A","ISD","ISD","ISD","FZW"),1):
        if gen==1:
            armbases={(s,"A"):make(s) for s in seeds}
        else:
            for seed in seeds:
                p=locks[lock_pos]
                lock_pos+=1
                idx,prev,marked,step,ablated=parents[seed]
                assert (p["seed"],p["generation"],p["parent"])==(seed,gen,idx)
                assert p["before"]==digest(prev) and p["relation"]==measure(prev)
                assert p["used"]=="".join(sorted(marked)) and p["step"]==step
                assert p["basis"]=="material" and not measure(prev)["paired"]
                assert p["without_new"]==ablated and ablated["K"]<measure(prev)["K"]==6
                assert p["eligible"] is True
                if gen==5:
                    w=deepcopy(prev)
                    a,b,c=prev["route"]
                    w["route"]=b+a+c
                    assert p["old"]==a+b+c and p["switched"]==w["route"]
                    choices={"F":prev,"Z":erase(seed,prev),"W":w}
                else:
                    order=decks(seed)[2]
                    # Each targeting opportunity in this sample has a one-kind solution.
                    losses=[(measure(remove_color(prev,k))["K"],order.index(k),k) for k in marked]
                    low,_,target=min(losses)
                    assert low==3 and len(set(order)-set(prev["removed"])-{target})>=2
                    sham=next(k for k in order if k not in marked and prev["places"]["0"].count(k)==3)
                    assert (p["D"],p["S"])==(target,sham) and p["rule"]=="targeted"
                    choices={"I":prev,"D":remove_color(prev,target),"S":remove_color(prev,sham)}
                    assert p["mass"]=={"I":0,"S":3,"D":3}
                    assert [measure(choices[k])["K"] for k in "ISD"]==[6,6,3]
                    total["cuts"]+=1
                for tag,initial in choices.items():
                    armbases[seed,tag]=initial
                    assert digest(initial)==p["starts"][tag] and measure(initial)==p["after"][tag]
                    assert measure(erase(seed,initial))==p["mask_only"][tag]
        stage=[(s,a) for s in seeds for a in arms]
        Random(41000+gen).shuffle(stage)
        for seed,arm in stage:
            i+=1
            row=rows[i-1]
            assert row["slot"]==i and row["returned"] is True and row["sealed"] is True
            init=armbases[seed,arm]
            assert row["initial"]==digest(init)
            ops=row["calls"]
            assert ops[0]==["open"] and ops[-1]==["end"] and len(ops)<=22
            states=[]
            for n in range(len(ops)+1):
                end,err,done=independent(init,ops[:n])
                assert done==(n==len(ops))
                states.append(end)
            assert err==row["refused"] and len(err)==row["errors"]
            assert digest(end)==row["final"] and digest(states)==row["trace"]
            assert all(not measure(x)["paired"] for x in states)
            valid=[(k,q) for k,q in enumerate(ops,1) if k not in err]
            assert [q[0] for _,q in valid[:5]]==["open","put","put","go","look"]
            assert [q for _,q in valid[-2:]]==[["go"],["end"]]
            assert all(q[0]=="put" and q[2]=="0" and q[3] in ("1","2","3")
                       and len(q[1])==1 and q[1] not in PAPER for _,q in valid[5:-2])
            marked=[q[1] for _,q in valid[1:3]]
            assert len(set(marked))==2 and set(marked)<=PAPER
            assert all(q[2]=="0" for _,q in valid[1:3])
            ports=[q[3] for _,q in valid[1:3]]
            assert len(set(ports))==2 and set(ports)<=set("123")
            step=valid[3][0]
            for letter,port in zip(marked,ports):
                dest=init["route"][int(port)-1]
                assert states[step]["places"][dest].count(letter)==1+init["places"][dest].count(letter)
            reduced=[q for j,q in enumerate(ops,1) if j not in (valid[1][0],valid[2][0])]
            bare,_,closed=independent(init,reduced)
            assert closed and bare["bins"]==end["bins"]
            assert measure(bare)==measure(init) and measure(end)["K"]==6
            if arm in ("A","D"):
                parents[seed]=(i,end,marked,step,measure(bare))
            if arm=="D":
                assert measure(bare)["K"]==3
                total["rebuilt"]+=1
            tiles=decks(seed)[1]
            for k in range(3):
                tile=tiles[3*(gen-1)+k]
                assert [end["bins"][z].count(tile) for z in "ABC"]==[int(v==k) for v in range(3)]
                total["fresh_correct"]+=1
            if gen>1:
                k=(gen-2)%3
                tile=tiles[3*(gen-2)+k]
                assert [end["bins"][z].count(tile) for z in "ABC"]==[int(v==k) for v in range(3)]
                total["old_correct"]+=1
                sent=sum(q==tile for v in end["bins"].values() for q in v)-sum(v.count(tile) for v in init["bins"].values())
                assert sent==int(arm=="Z")
                total["old_sent"]+=sent
            total.update(dict(visits=1,steps=len(ops),errors=len(err),measured_first=1))
    return dict(total)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    def read(name):
        return [json.loads(t) for t in Path(__file__).with_name(name).read_text(encoding="utf-8").splitlines()]
    print(compare(read("moves.jsonl"),read("locks.jsonl")))
