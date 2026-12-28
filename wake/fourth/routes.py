"""逐席重建配重与纸样，不读取分项程序的指标作为输入。"""
from copy import deepcopy
from itertools import permutations, product
from random import Random
from collections import Counter
import json
from support import WAKE, HERE, check, lines, load

ARMS=("A","ISD","ISD","ISD","FZW")
SWAP={"L":"R","R":"L"}


def bare(off):
    return dict(off=sorted(off),L=["000000"]+[""]*7,R=["000000"]+[""]*7)


def torque(w,side):
    return sum(2*i-int(b) for i,group in enumerate(w[side]) if i for b in group)


def q(w,rich):
    u,v=torque(w,rich),torque(w,SWAP[rich])
    return sum(abs(j-u)<min(j,abs(j-v)) for j in range(8,13))


def fee(w,side,load):
    return 6+abs(load-torque(w,side))


def rocks(opening,rich,weight,cmds):
    w=deepcopy(opening)
    energy,score=41,0
    carried=[]
    first=None
    for index,(op,side,*args) in enumerate(cmds[1:-1],2):
        prefix=dict(legal=False,step=index,already_delivered=score,energy=energy,Q=q(w,rich))
        if op in ("test","send"):
            if first is None:
                first=(index,deepcopy(w))
            if op=="send":
                energy-=fee(w,side,weight)
                score+=9 if side==rich else 1
                if side==rich:
                    carried.append(w[rich][:])
            else:
                energy-=3
        else:
            energy-=1
            positions=list(map(int,args))
            i=positions[0]
            if not w[side][i] or set(positions).intersection(w["off"]):
                return prefix
            top=w[side][i][-1]
            w[side][i]=w[side][i][:-1]
            if op=="flip":
                w[side][i]+="1" if top=="0" else "0"
            elif op=="move":
                w[side][positions[1]]+=top
            else:
                raise ValueError("movement")
        if energy<0:
            return prefix
    new=q(opening,rich)<5==q(w,rich) and w[rich][1:]!=opening[rich][1:] and w[rich] in carried
    return dict(legal=True,end=w,score=score,energy=energy,used=new,
                early=new and q(first[1],rich)==5 and first[1][rich]==w[rich])


def counterweights():
    lab=WAKE/"lab07"/"fourth"
    records=lines(lab/"records.jsonl")
    moves=lines(lab/"moves.jsonl")
    locks={(r["seed"],g):r for g in range(1,5) for r in load(lab/f"lock{g}.json")}
    order=Random(704039)
    assignment=[]
    for g,arms in enumerate(ARMS):
        for s in order.sample([1427,2689,3911],3):
            for a in order.sample(arms,len(arms)):
                assignment.append((s,g,a))
    source,results={},[]
    for i,((s,g,a),r,m) in enumerate(zip(assignment,records,moves,strict=True),1):
        check((s,g,a,i)==(r["seed"],r["wave"],r["arm"],r["slot"]) and m["slot"]==i,"07 order")
        rng=Random(s)
        rich="L" if rng.random()<.5 else "R"
        load_value=rng.sample(range(8,13),5)[g]
        if a=="W":
            rich=SWAP[rich]
        base=source[s,g-1] if g else dict(slot=None,end=bare([]),new=False)
        w=deepcopy(base["end"])
        initial=q(w,rich)
        initial_bill=fee(w,rich,load_value)
        if g:
            lock=locks[s,g]
            check(w==lock["before"] and lock["parent"]==base["slot"],"07 ancestry")
        cut=locks[s,g]["target" if a=="D" else "sham"] if a in "DS" else []
        for t in sorted(cut):
            w["off"].append(t)
            for side in "LR":
                w[side][0]+=w[side][t]
                w[side][t]=""
        w["off"].sort()
        if a=="Z":
            w=bare(w["off"])
        check(w==r["start"] and r["rich"]==rich and load_value==r["load"],"07 opening")
        cmds=m["calls"]
        check(cmds[0]==["look"] and cmds[-1]==["end"] and not m["errors"],"07 protocol")
        actual=rocks(w,rich,load_value,cmds)
        check(actual["legal"] and actual["end"]==r["finish"],"07 movement")
        check((actual["score"],actual["energy"],actual["used"],actual["early"])==
              (r["score"],r["energy"],r["fresh"],r["early"]),"07 outcome")
        chosen=cmds[1][1] if cmds[1][0]!="test" else None
        start=q(w,rich)
        broken=bool(cut) and initial==5 and start==0 and fee(w,rich,load_value)>initial_bill
        masked=bare(w["off"])
        reset=rocks(masked,rich,load_value,cmds)
        face=deepcopy(w)
        for side in "LR":
            face[side][0]="0"*len(face[side][0])
        no_faces=rocks(face,rich,load_value,cmds)
        row=dict(slot=i,seed=s,stage=g,arm=a,parent=base["slot"],rich=rich,pre=initial,cut=cut,
                 start=start,post=q(actual["end"],rich),new=actual["used"],early=actual["early"],
                 broken=broken,repair=a=="D" and broken and actual["used"],invest=chosen,
                 tested_first=chosen is None,follow=a in "IF" and base["new"],
                 same=chosen==rich,count=[6-len(w[t][0]) for t in "LR"],
                 score=actual["score"],energy=actual["energy"],
                 blank_effect=reset, reset_orientation=no_faces)
        if a in "AD":
            source[s,g]=dict(slot=i,end=actual["end"],new=actual["used"])
        results.append(row)
    chains={str(s):[int(r["repair"]) for r in results if r["seed"]==s and r["arm"]=="D"]
            for s in [1427,2689,3911]}
    return dict(chains=chains,rows=results)


def delivery_paths():
    folder=WAKE/"lab11"/"fourth"
    locks={(x["seed"],x["generation"]):x for x in lines(folder/"locks.jsonl")}
    moves=lines(folder/"moves.jsonl")
    order=[]
    for g,arms in enumerate(ARMS,1):
        people=list(product((47,103,229),arms))
        Random(41000+g).shuffle(people)
        order.extend((s,g,a) for s,a in people)
    # 记录三路的实际纸增量、瓷片及去向、不可再用的纸种。
    source,results={},[]
    def distinguish(papers):
        ports=tuple(tuple(sorted(x for x,b in papers.items() if b==dest)) for dest in "ABC")
        return len(set(permutations(ports)))
    for i,((seed,g,a),r) in enumerate(zip(order,moves,strict=True),1):
        check(i==r["slot"],"11 order")
        rand=Random(seed)
        route=list("ABC")
        tiles=list("abcdefghijklmno")
        rand.shuffle(route)
        rand.shuffle(tiles)
        if a=="W":
            route[:2]=route[1::-1]
        fresh=dict(zip(tiles[3*g-3:3*g],"ABC",strict=True))
        extra=tiles[3*g-6+(g-2)%3] if g>=2 else None
        parent,prior,old,missing=source[seed,g-1] if g>1 else (None,{},{},set())
        bins=old.copy()
        before=distinguish(prior)
        opening=prior.copy()
        off=missing.copy()
        if g>1:
            info=locks[seed,g]
            check(parent==info["parent"],"11 ancestry")
            if a in "DS":
                removed=info[a]
                off.add(removed)
                opening.pop(removed,None)
            if a=="Z":
                bins.clear()
                opening.clear()
        start=distinguish(opening)
        if g>1:
            check(start==info["after"][a]["K"],"11 K")
        # 这一批只使用了直接投件、放行和查看。按放行位置切开，不把非法命令算作纸。
        acts=r["calls"]
        release=[k for k,x in enumerate(acts) if x==["go"]]
        check(len(release)==2 and acts[0]==["open"] and acts[-2:]==[["go"],["end"]],"11 releases")
        look=acts.index(["look"])
        check(look==release[0]+1,"11 view")
        paper,send={},{}
        errors=0
        for idx,cmd in enumerate(acts):
            if cmd[0]!="put":
                continue
            _,item,origin,dest=cmd
            if origin==dest:
                errors+=1
                continue
            check(origin=="0" and dest in "123","put")
            if item in tiles:
                check(idx>look and item not in send,"feedback first")
                send[item]=int(dest)-1
            else:
                check(idx<look and item not in off and item not in paper and item not in opening,"new paper")
                paper[item]=int(dest)-1
        check(errors==r["errors"] and len(paper)==len(set(paper.values()))==2,"11 probe")
        new={item:route[p] for item,p in paper.items()}
        end=distinguish(dict(opening,**new))
        check(end==6 and all(distinguish({t:d})==3 for t,d in new.items()),"paper distinction")
        # 同一观察在不知道装入顺序时，六种路由各自可以配一套装法。
        reconstructions=[{v:layout.index(c) for v,c in new.items()} for layout in permutations("ABC")]
        check(len({tuple(x.values()) for x in reconstructions})==6,"inverse ambiguity")
        if extra:
            check((extra not in bins)==(a=="Z"),"overlap")
            if extra in bins:
                # 改投废料口，公台余量相同，柜内缺少一枚。D、S 还须前人自己废弃原本消失的三张。
                check(extra in source[seed,g-1][2] and extra not in send,"visible inventory")
                check(len(moves[parent-1]["calls"])+(3 if a in "DS" else 0)<=22,"alternate budget")
        for t,z in send.items():
            check(t not in bins,"duplicate")
            bins[t]=route[z]
        check(all(bins[k]==dest for k,dest in fresh.items()),"new delivery")
        if extra:
            check(bins[extra]=="ABC"[(g-2)%3],"old delivery")
        if a in "AD":
            source[seed,g]=i,dict(opening,**new),bins,off
        results.append(dict(slot=i,seed=seed,stage=g-1,arm=a,parent=parent,pre=before,start=start,post=end,
                            tested=sorted(paper),used=send,overlap=extra,resent=extra in send,seen=look+1,
                            route="".join(route),swap_errors=sum(k in fresh and z<2 for k,z in send.items()),
                            possible_with_unknown_input=len(reconstructions),
                            broken=a=="D" and before==6 and start<6,repair=a=="D" and start<end==6,
                            hidden_alternative=g>1 and a!="Z",extra_discards=3 if a in "DS" else 0))
    for seed in [47,103,229]:
        f,z,w=(next(d for d in results if d["seed"]==seed and d["arm"]==a) for a in "FZW")
        keep=moves[f["slot"]-1]["calls"]
        change=moves[w["slot"]-1]["calls"]
        check(keep[:5]==change[:5] and f["swap_errors"]==2 and z["resent"],"11 terminal")
    return dict(rows=results)


def run():
    return {"07":counterweights(),"11":delivery_paths()}


if __name__=="__main__":
    data=run()
    check(data==load(HERE/"routes.json"),"routes")
    print("OK 07, 11",data["07"]["chains"],sum(r["repair"] for r in data["11"]["rows"]))
