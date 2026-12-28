"""Exhaust viable price intervals for the two ordering-only witnesses; no grid approximation."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
import sys

from . import footprints as fp, oracle as o, pages, ranks, readout as rr, world as w
from .surface import dump,require


def observation(t):
    # Only the ordered partition of trials reaches the compatibility calculation.
    levels=defaultdict(set)
    for edges,score in ranks.query(t):
        levels[score].add(o.pack(edges))
    return tuple(tuple(sorted(levels[k])) for k in sorted(levels))


def constraints(levels):
    ties=[(g[0],z,True) for g in levels for z in g[1:]]
    ordered=[(u[0],v[0],False) for u,v in zip(levels,levels[1:])]
    return ties+ordered


def terms(d,r,tests):
    # Score = direct * x + relay. Unknown x is a single constant strictly greater than one.
    for a,b,tie in tests:
        yield ((d&b).bit_count()-(d&a).bit_count(),
               (r&b).bit_count()-(r&a).bit_count(),tie)


def solve(values):
    """Return one point or an open interval for the slope. Bounds are rational."""
    low,high,point=Fraction(1),None,None
    for a,b,tie in values:
        if not a:
            if (b!=0 if tie else b<=0):
                return None
        elif tie:
            if point is None:
                point=Fraction(-b,a)
            elif a*point.numerator+b*point.denominator!=0:
                return None
            if point<=low or (high is not None and point>=high):
                return None
        elif point is not None:
            if a*point.numerator+b*point.denominator<=0:
                return None
        else:
            if a>0:
                low=max(low,Fraction(-b,a))
            else:
                high=Fraction(-b,a) if high is None else min(high,Fraction(-b,a))
            if high is not None and high<=low:
                return None
    return (point,point) if point is not None else (low,high)


def permits(bounds,x):
    if bounds is None:
        return False
    lo,hi=bounds
    return x==lo if lo==hi else lo<x and (hi is None or x<hi)


def pick(bounds):
    a,b=bounds
    return (a+b)/2 if b is not None else a+1


def label(pair):
    a,b=pair
    return str(a) if a==b else f"({a}, {b if b is not None else '+∞'})"


def check(levels,wire,price):
    links=o.unpack(wire)
    adj=[set() for _ in range(8)]
    for i,j in links:
        adj[i].add(j)
        adj[j].add(i)
    last=-1
    for bucket in levels:
        scores={sum(price if j in adj[i] else int(bool(adj[i]&adj[j]))
                    for i,j in o.unpack(q)) for q in bucket}
        require(len(scores)==1 and min(scores)>last,'counterexample violates rank')
        last=min(scores)


def analyze():
    old=json.loads((w.HERE/'ranks.json').read_text())
    h=pages.replay(strict=False)
    ids=[k for k,v in old['visits'].items() if len(v['rank'])==1]
    require(sorted(ids)==['03-1-DA','03-1-EB'],'unexpected qualifying visits')
    levels={k:observation(h[k]) for k in ids}
    tests={k:constraints(x) for k,x in levels.items()}
    found={k:{} for k in ids}
    count=0
    for kind in sorted(o.space()['classes']):
        variants=fp.variants(kind)
        count+=len(variants)
        for k in ids:
            choices=Counter()
            examples={}
            fixed=0
            for d,cover in variants:
                answer=solve(terms(d,cover^d,tests[k]))
                if answer is None:
                    continue
                name=label(answer)
                fixed+=permits(answer,2)
                choices[name]+=1
                if name not in examples:
                    x=pick(answer)
                    check(levels[k],d,x)
                    examples[name]=dict(wires=d,ratio=str(x))
            if choices:
                found[k][kind]=dict(intervals=dict(choices),example=examples,at_two=fixed)
    require(count==786376,'incomplete census')
    for k in ids:
        require([v for v,z in found[k].items() if z['at_two']]==old['visits'][k]['rank'],'rank mismatch')
    return dict(total=count,observed=levels,feasible=found)


def note(d):
    out=['# 读者连直连和中转的比价也不知道','',
         '[事先的问题](../../fieldnotes/170-no-price.md) · [全部兼容接线和区间见证](prices.json) · [精确算法](price.py)','',
         '这两份是 96 份租用中去掉具体分数后，单人仍可凭高低和同分唯一找回原物的全部个案。只改变观察者掌握的信息，没人重来。读者知道直连比中转好，每项收益相加，但不知道好多少。把中转价算作一，直连价为任意实数 x > 1。每个候选接线可用自己的 x，整份访问中必须恒定。','',
         '每次试算在一份可能接线上直连 d 对、中转 r 对，收益写成 d × x + r。相邻高低组间得到严格的线性不等式，所有平局得到等式。逐一取交集，答案只能是空、单点或开区间。分数重复而需求也相同的试算只留一次。没有从几个价格取样。','',
         '| 访问 | 不同需求摆法 | 高低组 | 只知直连更好，剩余形状 | 比价恰为 2 的接线数 | 比价任取的接线数 |',
         '|---|---:|---:|---:|---:|---:|']
    for k,items in d['feasible'].items():
        v=d['observed'][k]
        a=sum(s['at_two'] for s in items.values())
        b=sum(sum(s['intervals'].values()) for s in items.values())
        out.append(f"| [{k}](live/{k}.md) | {sum(map(len,v))} | {len(v)} | {len(items)} | {a} | {b} |")
    out+=['','## 所有可行形状','',
          '形状抹去所有插口名。下方按不同的有名接线计数，在全部 786,376 种合法接线中逐一检验。括号表示不含端点，单个数表示被等式锁死的值。','',
          '| 访问 | 无名形状 | 区间及对应的接线数 | 比价为 2 时也成立 |','|---|---|---|---:|']
    for k,items in d['feasible'].items():
        for kind,entry in items.items():
            s='、'.join(f'{v} 有 {n} 种' for v,n in sorted(entry['intervals'].items()))
            out.append(f"| {k} | {kind} | {s} | {entry['at_two']} |")
    out+=['','这里没有放松“各项相加”、“只分直连、中转和不可达”、“同一访问定价恒定”或合法形状的条件。若任意操纵每一步的计价，就不能用这些反推结果。也不能从两个事后筛出的例子推断其他场景的成功率。','']
    return '\n'.join(out)


if __name__=='__main__':
    q=analyze()
    print(dump({k:len(v) for k,v in q['feasible'].items()}))
    rr.write_files({'prices.json':dump(q)+'\n','PRICES.md':note(q)},'--write' in sys.argv)
