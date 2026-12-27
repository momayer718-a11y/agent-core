"""Exact count under a shared random relabeling of the two positive controls."""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import factorial
import sys
from . import readout as ro, world as w, theory as th
from .surface import dump,require

ORDERS=factorial(10)


def mask(items):
    return sum(1<<i for i in items)


def orient(edges,z):
    # Choose the side reached by the first singleton. Both of its pairs must appear
    # before either of the two other pairs. A pair appears at its earlier endpoint.
    require(z in th.candidates(edges),'requested arrangement not compatible')
    singles=set(w.ALL)-{v for pair in edges for v in pair}
    rules=[]
    for within in (True,False):
        here,there=[mask([v for v in singles if (v in z)==s]) for s in (within,not within)]
        early=[mask(pair) for pair in edges if (pair[0] in z)==within]
        late=sum(mask(pair) for pair in edges if (pair[0] in z)!=within)
        require(len(early)==2 and here.bit_count()==there.bit_count()==1,'orientation')
        rules.append(((there,here),(late,early[0]),(late,early[1])))
    return rules


@lru_cache(None)
def extensions(rules):
    # A, B means: before any member of A, at least one member of B has to appear.
    ways=[0]*1024
    ways[0]=1
    for seen in range(1023):
        if not ways[seen]:
            continue
        left=1023^seen
        for forbid,need in rules:
            if not seen&need:
                left&=~forbid
        while left:
            vertex=left & -left
            ways[seen|vertex]+=ways[seen]
            left-=vertex
    return ways[-1]


def pair(b):
    l=w.layout(b)
    marks=[w.trace(w.target(b,a),l['rotors'][1]) for a in 'AB']
    sides=[orient(m,w.target(b,a)) for m,a in zip(marks,'AB',strict=True)]
    require(all(extensions(rule)==ORDERS//12 for r in sides for rule in r),'skewed convention')
    both=sum(extensions(r+s) for r,s in product(*sides))
    counts=[ORDERS-ORDERS//3+both,ORDERS//3-2*both,both]
    require(min(counts)>=0 and sum(counts)==ORDERS,'renaming count')
    actual=[]
    for a,m in zip('AB',marks,strict=True):
        view=dict(contacts=w.print_edges(m,l['names'][2]),letters=w.ABC[2])
        _,choices,_=ro.parse(b,2,view)
        z=choices['12']
        target=w.target(b,a)
        actual.append(dict(mark=view['contacts'],recipe=w.displayed(b,2,z),target=w.displayed(b,2,target),
                           exact=target==z,needed=next(k for k,v in choices.items() if v==target)))
    return dict(b=b,counts=counts,cards=actual,fixed=sum(r['exact'] for r in actual))


def gather():
    rows=[pair(b) for b in w.SEEDS]
    coeff=[1]
    for row in rows:
        nxt=[0]*(len(coeff)+2)
        for i,n in enumerate(coeff):
            for k,v in enumerate(row['counts']):
                nxt[i+k]+=v*n
        coeff=nxt
    denominator=ORDERS**18
    require(sum(coeff)==denominator and sum(i*n for i,n in enumerate(coeff))==6*denominator,
            'unexpected mean')
    observed=sum(row['fixed'] for row in rows)
    return dict(rows=rows,per_seed=ORDERS,overall=coeff,den=denominator,actual=observed,
                high=str(Fraction(sum(coeff[observed:]),denominator)),
                low=str(Fraction(sum(coeff[:observed+1]),denominator)))


def note(d):
    rows=d['rows']
    both=[v['counts'][2] for v in rows]
    lines=['# 同一批工件一起换名，一个固定写法能猜中几次','',
           '[后继进入前提出的检查](../../../fieldnotes/229-name-alone.md) · [计算](renaming.py) · [全部分布](renaming.json)','',
           '只使用两种预置的正向对照 ZA、ZB。一个固定写法把清单前两对和较早的落单工件放在一起。十件的换名决定接触对在清单上的次序，也决定哪一个落单工件排在前面。先算这个写法，不代替实际作答。','',
           f"固定原来的 18 套名字，它会命中 {d['actual']}/36 次。若每个种子独立重抽名字但同种子两张表始终共用，平均命中 6 次。每个种子两张同时命中的换名数从 {min(both):,} 到 {max(both):,} 不等。每个种子共有 {ORDERS:,} 种换名。若两张独立换名，同时命中才是固定的 1/36。",'',
           '| 种子 | 两张都不中 | 中一张 | 两张都中 | 本次 ZA 所需写法 | ZB 所需写法 | 12 实中 |',
           '|---:|---:|---:|---:|---|---|---:|']
    for row in rows:
        lines.append('| '+' | '.join(map(str,[row['b'],*row['counts'],*[r['needed'] for r in row['cards']],row['fixed']]))+' |')
    lines+=['','## 如何枚举','',
            '清单按每一对里靠前的字母排。任取目标的一侧，要求它的落单工件比另一侧的落单工件早出现。再要求本侧两对各至少有一件排在另一侧全部四个配对工件之前。两个要求合起来，恰好让这个固定写法交出目标。','',
            '每次加入下一个字母，用已出现的工件集合计数，扩展到所有十件。每一侧的一个指定方向都恰好允许 10! / 12 种顺序，任一方向合计 10! / 6。两张表各自的两个方向交叉成四种条件，逐一计数后相加。18 组各自的三种计数卷积，给出总命中数 0 到 36 的分布。','',
            '每组两个正向对照的相互依赖保留了。这项计算针对一个固定写法在重新命名下的敏感性，不能把它当作实际来访者的抽样分布，更不能由此断言来访者有某种意图。','']
    return '\n'.join(lines)


def files():
    d=gather()
    return {'renaming.json':dump(d)+'\n','RENAMING.md':note(d)}


if __name__=='__main__':
    th.save(files(),'--write' in sys.argv)
