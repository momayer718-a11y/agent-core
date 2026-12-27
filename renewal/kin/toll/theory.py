"""What if every solver is optimal but chooses uniformly on ties?
The 4,725 partial matchings and all 126 cuts are small enough to enumerate.
"""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import sys
from . import world as w
from .surface import dump,require

CELLS=tuple((0,)+tail for tail in combinations(range(1,10),4))


def crossings(z):
    return frozenset((a,b) for a,b in w.EDGES if (a in z)!=(b in z))


CUTS={z:crossings(z) for z in CELLS}


def kept(edges,z):
    return len(set(edges)-CUTS[z])


def gap(z,r):
    common=len(set(z)&set(r))
    return min(common,5-common)


def agreement(z,r):
    if z is None or r is None:
        return None
    return 45-len(CUTS[z]^CUTS[r])


@lru_cache(None)
def candidates(edges):
    return tuple(z for z in CELLS if not CUTS[z].intersection(edges))


def matchings(v):
    if not v:
        yield ()
    else:
        for k in range(1,len(v)):
            for tail in matchings(v[1:k]+v[k+1:]):
                yield ((v[0],v[k]),)+tail


def all_matchings():
    for lone in w.EDGES:
        yield from matchings(tuple(i for i in w.ALL if i not in lone))


def kernel():
    records=defaultdict(list)
    for edges in all_matchings():
        fits=candidates(edges)
        require(len(fits)==6,'not six compatible partitions')
        for z in fits:
            records[z].append(edges)
    require(len(records)==126 and all(len(set(v))==225 for v in records.values()),'wrong support')
    ans={}
    n=0
    for z in CELLS:
        hits=Counter(q for group in records[z] for q in candidates(group))
        require(hits[z]==225 and len(hits)==126 and
                all(hits[q]==9 for q in CELLS if q!=z),'asymmetric kernel')
        n+=sum(hits.values())
    for r in CELLS:
        z=CELLS[0]
        k=gap(r,z)
        dist=Counter(kept(links,r) for links in records[z])
        row=[dist[i] for i in range(5)]
        require(k not in ans or ans[k]['counts']==row,'different neighbors')
        ans[k]=dict(counts=row,mean=str(Fraction(sum(a*b for a,b in dist.items()),225)))
    indep=Counter(kept(links,CELLS[0]) for links in all_matchings())
    require(sum(indep.values())==4725 and indep[4]==225,'independent compatibility')
    return dict(gaps=ans,choices=n,unrelated=[indep[i] for i in range(5)])


def exact(r):
    return Fraction(1,126)+Fraction(125,126)*Fraction(4,25)**r


def steps():
    path=[]
    prev=Fraction(1)
    for r in range(1,11):
        p=prev/6+(1-prev)/150
        never=Fraction(1,6)**r
        require(p==exact(r),'power')
        path.append(dict(n=r,same=str(p),unchanged=str(never),back=str(p-never),
                         last_return=str((1-prev)/150)))
        prev=p
    return path


def fixed(b,z,t):
    first=w.trace(z,w.layout(b)['rotors'][1])
    available=candidates(first)
    possible=0
    kept_through=0
    for parent in available:
        second=w.trace(parent,w.layout(b)['rotors'][2])
        support=candidates(second)
        possible+=t in support
        kept_through+=parent==t and t in support
    return dict(hits=kept(first,t),once=int(t in available),twice=possible,
                through=kept_through,new=possible-kept_through)


def known():
    rows=[]
    for b in w.SEEDS:
        l=w.layout(b)
        for arm in 'AB':
            t=w.target(b,arm)
            alt=w.target(b,'B' if arm=='A' else 'A')
            e=tuple(l['base'])
            x=fixed(b,t,t)
            y=fixed(b,l['ref'],t)
            z=fixed(b,alt,t)
            require(x['once']==1 and x['through']==1,'incorrect exact route')
            null=dict(hits=kept(e,t),once=int(t in candidates(e)))
            rows.append(dict(b=b,arm=arm,self=x,ref=y,other=z,blank=null))
    return rows


def labels(n):
    return f'{100*float(Fraction(n)):.3f}%'


def gather():
    return dict(all=kernel(),steps=steps(),rows=known())


def save(files,write):
    for name,value in files.items():
        path=w.HERE/name
        if write:
            path.write_text(value)
        else:
            require(path.read_text()==value,'report drift '+name)

def note(q):
    d=q['all']
    lines=['# 即使下一班每次都拿满分，原关系也会很快消失','',
           '[先记的问题](../../../fieldnotes/205-drift.md) · [枚举程序](theory.py) · [结果](theory.json) · [三代方案](PLAN.md)','',
           '只在观察端做的基准。假设每一次都从槽内均匀独立产生四对接触，每位来访者把四对全放好，并在六个同分答案里均匀随机选择。没有假设实际模型会这样做。','',
           '## 只传一次','',
           '五件中选一件留单，其余四件两两相接，有 5 × 3 = 15 种。两槽合起来 225 种。十件里任选两件不接，其余八件两两相接，一共 4,725 种。对任意一张这样的表，最高分只需给每槽两对和一件单独的。把槽的名字也抹去，得到 6 种分法。','',
           '如果另一个分组和出发时不同，两边整体对调到最接近后，可能换掉一对或两对。逐一穷举，表中按目标的四对接触保住了几对计数。','',
           '| 用于对照的分组 | 0 对 | 1 对 | 2 对 | 3 对 | 4 对 | 平均保住 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for gap,r in d['gaps'].items():
        lines.append('| '+['未变','换一对','换两对'][gap]+' | '+' | '.join(map(str,r['counts']))+' | '+r['mean']+' |')
    lines+=['| 全体随机接触 | '+' | '.join(map(str,d['unrelated']))+' | 16/9 |','',
            '换一对和换两对，平均保住的数目不同，能保住全部四对的却同为 9/225。全体随机不看分组，恰好支持任一指定分组的机会为 225/4,725 = 1/21。','',
            '## 让它一代代传','',
            '遍历 126 个起点，每个各有 225 张接触表，每张有 6 个最高分动作，共 170,100 条路径。对每个起点，回到自己的概率为 225/(225 × 6) = 1/6。回到任何另一个指定分组的概率都是 9/(225 × 6) = 1/150。','',
            '设第 n 轮恰好等于最初分组的概率为 p(n)。起点是 p(0) = 1。下一轮若已在原组，回来机会为 1/6。若不在原组，回来机会为 1/150。','',
            '~~~text','p(n+1) = p(n)/6 + (1-p(n))/150',
            'p(n)   = 1/126 + (125/126) × (4/25)^n','~~~','',
            '在均匀、独立、总拿满分的特定条件下，每传一次，超出均匀猜测的那部分只剩下 16%。下表把一次也没丢过与失去后重现分开。','',
            '| 传几次 | 眼下重现 | 折算 | 始终未丢 | 中间丢过又重现 |',
            '|---:|---|---:|---|---|']
    for row in q['steps'][:5]:
        lines.append(f"| {row['n']} | {row['same']} | {labels(row['same'])} | {row['unchanged']} | {row['back']} |")
    lines+=['','传两次以后，恰好回到起点有 1/30。其中 1/36 是一直在，1/180 是中间没了又恰好回来。传三次以后，重现的情况中，曾经丢过的已多于从未丢过的。这里只演算这种理想传递，不能当作新模型会话。','',
            '## 在实际选定的转盘上','',
            '此处不再换无限多转盘。只用事前定好的 18 个种子，每个目标各看一次，共 36 次。每一行的“输入”表示假设初始就这样做。没有把实际第一代选择用于下表。两次接触之间及最后都均匀选最高分方案，一次对应 6 种，两次对应 36 种。','',
            '| 输入 | 目标保住的接触 / 144 | 能满分回到目标 / 36 | 传一次恰好回到目标 | 传两次恰好回到目标 |',
            '|---|---:|---:|---:|---:|']
    for name,k in [('本侧目标槽压','self'),('现成单 H 槽压','ref'),('另一侧目标槽压','other'),('全体随机接触','blank')]:
        rows=[r[k] for r in q['rows']]
        hits=sum(t['hits'] for t in rows)
        once=sum(t['once'] for t in rows)
        again='—' if k=='blank' else str(sum(t['twice'] for t in rows))+' / 1,296'
        lines.append(f'| {name} | {hits} | {once} | {once} / 216 | {again} |')
    lines+=['','H 和全体随机恰好都没有一次保住全部四对。这是这批种子的实际特性，不能推广为随机接触永远不行。反过来，另一边的槽压有四次碰巧与本边目标相容。第二代若严格拿满分，H 和无关压痕在这些种子里不能完整还原目标。第三代仍可能重现，即便中间必定丢失过。','',
            '这里的“传两次”对所有起点统一按两次都有同组奖励来算。全体随机行这里只做第一步对照。第三代实访只预定了 K、C 两项的后继，且有一个同酬版本，比较时必须区分。','']
    return '\n'.join(lines)


if __name__=='__main__':
    report=gather()
    print(report['all'])
    save({'THEORY.md':note(report),'theory.json':dump(report)+'\n'},'--write' in sys.argv)
