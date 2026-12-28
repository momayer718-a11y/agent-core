"""实访后对照。只操作只读副本，不把新摆法回填给访客。"""
from copy import deepcopy
from itertools import combinations, permutations
from collections import Counter
import json
from world import (COLORS, GRAINS, SEEDS, check, contacts, order, probe, read, lock,
                   branch, schedule, run)
from rowcheck import extrapolate
from replay import BASE, load, reconstruct, verify, final_lock


def exchange(world,p,q):
    clone=deepcopy(world)
    b=clone["board"]
    b[p],b[q]=b[q],b[p]
    return clone


def pairs(board,kind):
    return [(p,q) for p,q in combinations(sorted(board),2)
            if board[p] in kind and board[q] in kind and board[p]!=board[q]]


def joint(board,old,w_pick):
    # 只信旧接触，另加一一对应。此处允许补全，不改预登记的 R。
    agreed=read(board)
    possible=[]
    for colors in permutations(COLORS):
        table=dict(zip(GRAINS,colors))
        if all(table[g]==c for g,c in agreed.items()):
            possible.append(order(4,table))
    check(order(4,old) in possible)
    return dict(consistent_orders=sorted(possible),
                same_two=sum(p[:2]==w_pick[:2] for p in possible))


def bench(world):
    b=world["board"]
    check(extrapolate(world)==world["ink"])
    cold=[]
    for p,q in pairs(b,COLORS):
        alt=exchange(world,p,q)
        if contacts(alt["board"])!=contacts(b):
            continue
        check(probe(alt)==probe(world))
        if extrapolate(alt)!=world["ink"]:
            cold.append([p,q])
    # 反过来只交换不同纹纸，行内颜色完全不变。
    dry=[]
    for p,q in pairs(b,GRAINS):
        alt=exchange(world,p,q)
        check(extrapolate(alt)==world["ink"])
        dry.append((probe(alt)["R"],p,q))
    return dict(original_R=probe(world)["R"],color_swaps=len(pairs(b,COLORS)),
                preserve_contacts_break_row=cold,dry_swaps=len(dry),
                dry_result={str(k):v for k,v in sorted(Counter(k for k,_,_ in dry).items())},
                minimum=list(min(dry)) if dry else None)


def experiment(rows,locks):
    worlds,results=reconstruct(rows,locks)
    slots={key:i for i,key in enumerate(schedule())}
    boards=[]
    follow=[]
    final={}
    misleading=[]
    for seed in SEEDS:
        for stage in (1,2,3):
            entry,w=worlds[stage,seed,"D"]
            res=bench(w)
            boards.append(dict(seed=seed,stage=stage,**res))
            if stage==1:
                continue
            # 查看九份终态后挑出同一对格子。两种锁定也必须原样成立。
            check(["b2","c1"] in res["preserve_contacts_break_row"])
            alt=exchange(w,"b2","c1")
            check(extrapolate(alt) is None)
            new=lock(entry,alt,seed,3) if stage==2 else final_lock(alt,seed)
            check(new==locks[stage+1][str(seed)])
            for arm in ("ISD" if stage==2 else "FW"):
                key=stage+1,seed,arm
                i=slots[key]
                altered=branch(alt,arm,new)
                ref=worlds[key][0]
                check(ref["board"]!=altered["board"])
                check(extrapolate(ref)==w["ink"] and extrapolate(altered)!=w["ink"])
                # 随机分叉可能清除冲突，留下唯一但错误的行序。
                if extrapolate(altered) is not None:
                    misleading.append(dict(slot=i+1,row=extrapolate(altered),
                                           key=order(stage+1,ref["ink"]),
                                           predicted=order(stage+1,extrapolate(altered))))
                check(contacts(ref["board"])==contacts(altered["board"]))
                # 固定本来执行过的命令，只比验收、动作类别和新压出的颜色。
                a,u=run(ref,stage+1,rows[i]["calls"])
                b,v=run(altered,stage+1,rows[i]["calls"])
                check(u==v and a["attempts"]==b["attempts"] and a["stop"]==b["stop"])
                # 实际记录没有移片或清走，两个旧色片一直留在原位。
                check("移动" not in u and "清走" not in u)
                check(a["world"]==exchange(b["world"],"b2","c1"))
                follow.append(i+1)
            if stage==3:
                w_pick=results[slots[4,seed,"W"]]["pick"]
                final[str(seed)]=joint(w["board"],w["ink"],w_pick)
    return dict(planned=0,returned=0,sealed=0,boards=boards,matched_slots=sorted(follow),
                compatible_old=final,misleading=misleading)


if __name__=="__main__":
    rows,locks=load()
    verify(rows,locks,json.loads((BASE/"summary.json").read_text(encoding="utf-8")))
    answer=experiment(rows,locks)
    check(answer==json.loads((BASE/"alternatives.json").read_text(encoding="utf-8")))
    print("重放结果不变的固定命令组",len(answer["matched_slots"]))
    print("只按旧紧邻与一一对应可排出的不同末岗订单数",
          [len(item["consistent_orders"]) for item in answer["compatible_old"].values()])
