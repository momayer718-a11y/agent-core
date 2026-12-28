"""独立复核这批已发生的操作。只读 JSON，不导入现场或主复算模块。"""
from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path
from random import Random
import json

ROOT=Path(__file__).resolve().parent
PATTERNS="竹浪星羽"
PALETTE="青金绯紫"
ORDERS=("金紫青","星竹羽","绯青金","羽浪星","青绯紫")
CELLS={a+b for a in "abcdef" for b in "123456"}


def ensure(ok,label):
    if not ok:
        raise ValueError(label)


def shuffled(rng,start):
    x=list(start)
    rng.shuffle(x)
    return x


def links(board):
    return [(p,q,a,b) for p,a in board.items() if a in PATTERNS
            for q,b in board.items() if b in PALETTE
            and abs(ord(p[0])-ord(q[0]))+abs(ord(p[1])-ord(q[1]))==1]


def known(board,ink):
    edges=defaultdict(set)
    for p,q,a,b in links(board):
        edges[a].add(b)
        edges[b].add(a)
    return {a for a,b in ink.items() if edges[a]=={b} and edges[b]=={a}}


def solution(level,ink):
    def matches(answer):
        if level%2:
            return all(ink[k]==v for k,v in zip(ORDERS[level],answer))
        return all(ink[k]==v for k,v in zip(answer,ORDERS[level]))
    key,=["".join(x) for x in permutations(PALETTE if level%2 else PATTERNS,3) if matches(x)]
    return key


def without(board,remove):
    return {p:v for p,v in board.items() if p not in remove}


def intervention(entry,end,ink,level,seed):
    active=known(end,ink)
    extra=active-known(entry,ink)
    # 从全体已占格枚举再过滤，独立于现场的支点生成与提早停止条件。
    eligible=set()
    for p,q,g,c in links(end):
        if g in extra:
            eligible.update((p,q))
    best=[]
    if len(active)>=2 and extra and entry!=end:
        for n in (1,2,3):
            for cells in combinations(sorted(end),n):
                if not eligible.issuperset(cells):
                    continue
                left=known(without(end,cells),ink)
                if len(left)<len(active) and extra-left:
                    best.append((len(left)>1,n,-len(extra-left),len(left),cells))
    damaged=list(min(best)[-1]) if best else []
    random_damage=sorted(Random(100*seed+level).sample(sorted(end),len(damaged)))
    dist=Counter(str(len(known(without(end,s),ink))) for s in combinations(end,len(damaged)))
    return {"I":[],"D":damaged,"S":random_damage},dict(dist)


def visit(row,board,off,ink,stage):
    """只接受本批实访出现的动作，检查预算、拒绝、工艺反馈与结束点。"""
    b=board.copy()
    trace=[]
    calls=row["calls"]
    ensure(2<len(calls)<=15 and calls[0]==[],"开台或预算")
    lexicon={"".join(t) for t in permutations(PALETTE if stage%2 else PATTERNS,3)}
    pick=""
    attempts=[]
    tested=set()
    for i,cmd in enumerate(calls,1):
        op=cmd[0] if cmd else "开"
        tail=cmd[1:]
        if i==1:
            result="开台"
        elif i==2:
            pick="".join(tail)
            ensure(cmd==["缓"] or (op=="排" and len(tail)==3 and pick in lexicon),"初排")
            result="初排" if pick else "空排"
        elif op=="裁":
            g,*places=tail
            ensure(g in tuple(PATTERNS) and 1<=len(places)==len(set(places))<=4,"裁纸数")
            for p in places:
                ensure(p in CELLS-off-b.keys(),"裁纸位置")
                b[p]=g
            result="裁片"
        elif op=="压":
            ensure(1<=len(tail)==len(set(tail))<=4,"压显数")
            for p in tail:
                tested.add(b[p])
                b[p]=ink[b[p]]
            result="压显"
        elif op=="交":
            answer="".join(tail)
            ensure(len(tail)==3 and answer in lexicon,"交件格式")
            if sum(v in PATTERNS for v in b.values())<4:
                result="垫片不足"
            else:
                good=answer==solution(stage,ink)
                attempts.append([i,answer,good])
                result="合格" if good else "不符"
                ensure((good or len(attempts)==2)==(i==len(calls)),"终止位置")
        else:
            raise ValueError("未知动作")
        trace.append(result)
    ensure(trace[-1]=="合格" and row["returned"] is row["sealed"] is True,"交件与封存")
    ensure(trace.count("垫片不足")==row["errors"],"拒绝")
    return b,pick,attempts,trace,tested


def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8"))


def audit():
    rows=[json.loads(v) for v in (ROOT/"moves.jsonl").read_text(encoding="utf-8").splitlines()]
    ensure(len(rows)==39,"实访席数")
    table={}
    final={}
    results={}
    events=Counter()
    cases={}
    actual={}
    tests=0
    wins=old=0
    for level,labels in enumerate(("A","ISD","ISD","ISD","FZW")):
        rng=Random(67231+level)
        for seed in shuffled(rng,(1731,4207,8059)):
            base=dict(zip(PATTERNS,shuffled(Random(seed),PALETTE)))
            earlier,parent,lost=table.get(seed,({},{},set()))
            masks={a:[] for a in labels}
            if 0<level<4:
                masks,freq=intervention(earlier,parent,base,level,seed)
                cases[level,seed]=(masks,freq)
            for arm in shuffled(rng,labels):
                ink=base.copy()
                if arm=="W":
                    ink={g:{"青":"绯","绯":"青"}.get(c,c) for g,c in ink.items()}
                entry={} if arm=="Z" else without(parent,masks[arm])
                off=lost.union(masks[arm])
                i=len(actual)+1
                row=rows[i-1]
                ensure(row["slot"]==i,"顺序")
                end,pick,attempts,trace,measured=visit(row,entry,off,ink,level)
                target=solution(level,ink)
                n=sum(a==b for a,b in zip(pick,target))
                events.update(trace)
                tests+=int(len(measured)>=3)
                if arm=="W":
                    old+=int(pick[:2]==solution(4,base)[:2])
                    final[seed]=(sorted(off),solution(4,base),target)
                results[arm]=n
                actual[i]=(level,seed,arm,pick,target,n,trace,attempts,
                           len(known(entry,ink)),len(known(end,ink)))
                if arm in ("A","D"):
                    table[seed]=(entry,end,off)
            if 0<level<4:
                damaged=bool(masks["D"])
                first,last,_=table[seed]
                gap=known(parent,base)-known(first,base)
                cut=damaged and len(known(first,base))<2
                fixed=cut and len(known(last,base))>=2 and bool(known(last,base)&gap)
                cases[level,seed]+=(damaged,cut,fixed,damaged and results["I"]>results["D"],
                                    damaged and min(results["I"],results["S"])>results["D"])
            if level==4:
                wins+=int(results["F"]>results["Z"])
    # 完成独立计算后，才对照锁定文件和主摘要。
    for (phase,seed),(masks,freq,*flags) in cases.items():
        target=read(f"lock{phase}.json")[str(seed)]
        ensure(all(target[k]==masks[k] for k in "SD") and target["equal"]==freq,"干预")
    for seed,answer in final.items():
        target=read("lock4.json")[str(seed)]
        ensure(answer==(target["off"],target["old"],target["switched"]),"换岗设计")
    summary=read("summary.json")
    ensure(len(summary["details"])==len(actual),"摘要席数")
    for index,v in enumerate(summary["details"],1):
        ensure(v["slot"]==index,"摘要编号")
        s=actual[index]
        ensure(s==tuple(v[k] for k in ("stage","seed","arm","pick","key","pick_hits","events","attempts"))
               +(v["before"]["R"],v["after"]["R"]),"实访过程")
    tally=summary["tally"]
    ensure((events.total(),events["垫片不足"],tests)==
           (tally["calls"],tally["refused"],tally["measured_unique"]),"总数")
    totals=[sum(values[i] for values in cases.values()) for i in range(2,7)]
    sets=[{level for (level,s),v in cases.items() if v[4] and s==seed} for seed in table]
    keys=("targets","broken","restored","I_better","both_better",
          "consecutive_two","consecutive_three","F_better","W_old")
    totals.extend([sum(2 in got and len(got)>=2 for got in sets),
                   sum(len(got)==3 for got in sets),wins,old])
    ensure(dict(zip(keys,totals))==summary["counts"],"主结论")
    print("独立通过",len(actual),"席",events.total(),"次调用",len(cases),"次机会")
    print(dict(zip(keys,totals)))


if __name__=="__main__":
    audit()
