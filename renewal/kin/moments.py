"""Reconstruct the first three installation moments from incidence types, with exact integers."""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from math import factorial,prod
import sys

from . import graphs as g, world as w, oracle as o, pages, readout as rr
from .surface import require,dump

COUNT=factorial(8)
FULL=tuple(combinations(range(8),2))
NAMES={'11':'单边','211':'相接两边','1111':'分开两边',
       '222':'三角形','3111':'三叉','2211':'三段路','21111':'两条相接加一条独立边',
       '111111':'三条互不相接'}


def family(group):
    seq=Counter(k for edge in group for k in edge)
    return ''.join(map(str,sorted(seq.values(),reverse=True)))


CASES=tuple((family(group),group) for k in (1,2,3) for group in combinations(FULL,k))
SIZES=Counter(label for label,group in CASES)


@lru_cache(None)
def counts(demand):
    graph=set(demand)
    return Counter(name for name,s in CASES if all(e in graph for e in s))


@lru_cache(None)
def coefficients(tag):
    # Compute undirected one-hop and two-hop service directly on an unlabelled wiring.
    nodes=range(8)
    graph=o.shape(tag)
    adj={i:{z for edge in graph if i in edge for z in edge if i!=z} for i in nodes}
    weight={(a,b):(2 if b in adj[a] else int(bool(adj[a]&adj[b]))) for a,b in FULL}
    total=defaultdict(lambda:[0,0,0])
    for name,group in CASES:
        x=[weight[e] for e in group]
        # Contributions to first, second and third raw powers (unordered subsets).
        if len(x)==1:
            terms=[x[0],x[0]**2,x[0]**3]
        elif len(x)==2:
            terms=[0,2*prod(x),3*prod(x)*sum(x)]
        else:
            terms=[0,0,6*prod(x)]
        for j,item in enumerate(terms):
            total[name][j]+=item
    require(all(COUNT%SIZES[k]==0 for k in SIZES),'incompatible orbit')
    return {k:[u*(COUNT//SIZES[k]) for u in t] for k,t in total.items()}


def power_sums(demand,tag):
    a,b=counts(demand),coefficients(tag)
    return [sum(a[k]*b[k][j] for k in NAMES) for j in range(3)]


def from_histogram(demand,tag):
    levels=o.column(demand)[tag]
    multi=COUNT//sum(n for n,_ in levels.values())
    return [multi*sum(int(v)**j*n for v,(n,mask) in levels.items()) for j in (1,2,3)]


def examine(history):
    data=rr.analyze(history)
    codes=sorted(o.space()['classes'])
    totals=Counter()
    table=[]
    require(len(data['items'])==48 and set(SIZES)==set(NAMES),'incomplete data')
    for b,r in w.PAIRS:
        p=w.exposure(b,r)
        one,two=p['old'],p['broad']
        a,z=counts(one),counts(two)
        delta={k:a[k]-z[k] for k in NAMES}
        require(all(delta[k]==0 for k in ('11','211','1111','3111')) and
                delta['222']!=0,'lower order imbalance')
        signs=Counter()
        actual=[]
        for code in codes:
            first=power_sums(one,code)
            other=power_sums(two,code)
            require(first==from_histogram(one,code) and other==from_histogram(two,code),
                    'incidence reconstruction failure')
            require(first[:2]==other[:2],'unexpected moment difference')
            gap=first[2]-other[2]
            sign=rr.sign(gap)
            totals[sign]+=1
            signs[sign]+=1
            for row in data['items']:
                if (row['b'],row['r'],row['kind'])!=(b,r,code):
                    continue
                contributions={k:delta[k]*coefficients(code)[k][2] for k in NAMES}
                require(sum(contributions.values())==gap,'unexpected residual')
                actual.append(dict(id=row['id'],best={'old':o.ceiling(o.column(one),code),'broad':o.ceiling(o.column(two),code)},old=first,broad=other,
                                   contributions=contributions,delta=gap))
        require(len(actual)==2,'missing artifact')
        table.append(dict(b=b,r=r,types=delta,signs={k:signs[k] for k in '+=-'},
                          actual=sorted(actual,key=lambda a:a['id'])))
    return dict(cases=sum(totals.values()),types=NAMES,count=SIZES,signs={k:totals[k] for k in '+=-'},
                table=table)


def describe(q):
    f,s,t=[Fraction(v,COUNT) for v in q]
    return [str(f),str(s-f*f),str(t-3*f*s+2*f**3)]


def document(d):
    signs=d['signs']
    example=next(t for row in d['table'] for t in row['actual'] if t['id']=='05-1-NB')
    lines=['# 第一处可测的分布差别出现在三阶','',
           '[提出问题时的记录](../../fieldnotes/154-moments.md) · [精确重建](moments.py) · [按地块分解](moments.json)','',
           '固定一件七线实物。两张需求图每个点都有同样多的邻居，重接只换了对象。对每张图都试遍 40,320 种机器安排，记每种总分为 s。','',
           f"对 {d['cases']:,} 个配对比较，Σs、Σs² 逐一整数相等。Σs³ 只有 {signs['=']} 次相等。"
           f"原图一侧立方和较大有 {signs['+']} 次，重接图较大有 {signs['-']} 次。"
           '每对需求对全部 66 种无名实物各做一次，含重复需求图。48 件真实作品也逐件复算。这里是一项有限空间枚举，不能读成人的选择频率。','',
           '## 先看一个例子','',
           '第 5 块地第 1 个种子。用[重接组造出的东西](live/05-1-NB.md)。两批的均值和方差一模一样，但分布两边的形状不同。末列统计所有排列中的最高值。','',
           '| 安装到哪里 | 平均分 | 方差 | 三阶中心矩 | 分数立方和 | 最高分 |',
           '|---|---:|---:|---:|---:|---:|']
    for k,label in [('broad','自己的来源'),('old','另一边')]:
        values=example[k]
        lines.append(f"| {label} | {' | '.join(describe(values))} | {values[2]:,} | {example['best'][k]} |")
    lines+=['','这两批只是分配相同总量的得分方式不同。三阶中心矩是每个分数减去平均数后取立方，再对所有排法求平均。它对两侧长尾的差异敏感，不能单凭这个数预言最高分或选择。','',
            '## 为什么平均与波动被锁住','',
            '对任意一对插口 e，直达记 w(e)=2，不能直达但转一次可达记 1，否则记 0。对机器做随机一一安装，总分就是每一条需求落到的插口对的 w 相加。','',
            '1. 任何一条需求等可能落在 28 对中的一对。两图边数相同，平均和相同。','',
            '2. 平方里，单边自身的平方仍只看边数。交叉项只看两边是否共端点。任一共端点的需求对都等可能落在任一共端点的插口对上。这样的需求对数是每个顶点按度数取二组合再相加。逐点保度锁住这个数，余下互不相接的对数也就固定。于是方差也相等。','',
            '3. 立方里的单边项和只涉及两边的项同理。首次可能变化的部分是三条不同需求一起出现的乘积。三条无向边的形状只有五类。三叉的个数仍由度数取三组合锁住。三角形、三段路、相接两边加一条独立边、互不相接的三条边则可能改变。','',
            '具体算法在 28 对插口中逐个取一、二、三条，先以端点度数分型。某种类型的加权项按该类型所有插口子集取平均，乘需求中这种类型的个数，再乘 40,320。对一条边算 w、w²、w³。对两条不同边算 2uv 与 3uv(u+v)。对三条不同边算 6uvw。三阶以内这些项已经包括全部贡献。独立重建不需要遍历任何一种机器安装。逐项与旧穷举分布相核，全部一致。','',
            '**普遍结论只到前两阶。** 三阶一定不同不是定理。这次刻意选过三角形数不同的重接图。即便三角形数变了，其他形状的贡献仍可能抵消。下面是这一批的有限结果。知道两个环境的分布不同，也不能直接知道哪边曾经产生过眼前的物件。','',
            '## 按配对核验','',
            '各形状数和立方和都用原图减重接图。前四列为需求图中不同三边形状的数量差。正、平、负以全部 66 种实物计。最后两列是两件真实作品的立方和差。','',
            '| 地块与种子 | 三角形 | 三段路 | 相接加独立 | 互不相接 | 正 / 平 / 负 | A 作品 | B 作品 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in d['table']:
        info=' | '.join(f"{row['types'][k]:+}" for k in ('222','2211','21111','111111'))
        counts=rr.fmt(row['signs'][q] for q in '+=-')
        u,v=row['actual']
        lines.append(f"| {row['b']}-{row['r']} | {info} | {counts} | {u['delta']:+,} | {v['delta']:+,} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    data=examine(pages.replay(strict=False))
    print(data['cases'],data['signs'])
    rr.write_files({'moments.json':dump(data)+'\n','MOMENTS.md':document(data)},'--write' in sys.argv)
