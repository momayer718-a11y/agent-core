"""What the reward and geometry alone can accomplish, before using a single choice."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, permutations
from pathlib import Path
import sys

from . import graphs as g, oracle as o, world as w
from .surface import require, dump

PATH = w.HERE/'RULES.md'


def maximum(col):
    return max(o.ceiling(col,t) for t in col)


def interval(b,r,a):
    here,_ = o.details(b,r,a)
    best = maximum(here)
    s = o.spectrum(b,r,a,best)
    x,y,z = (s['counts'][q] for q in '+=-')
    return dict(best=best,shapes=len(s['types']),win=x,tie=y,loss=z)


def format3(v):
    return f"{v['win']} / {v['tie']} / {v['loss']}"


@lru_cache(None)
def count(degrees, links):
    """Independent polynomial count by assigning the first remaining vertex."""
    if links==0:
        return 1
    if len(degrees)<2 or 2*links>sum(degrees):
        return 0
    top,*rest=degrees
    return sum(count(tuple(sorted((d-int(i in q) for i,d in enumerate(rest)),reverse=True)),links-k)
               for k in range(min(top,links)+1)
               for q in combinations([i for i,d in enumerate(rest) if d],k))


def relays(net):
    return {p for p in g.P if p not in net and
            any(g.sort2(p[0],j) in net and g.sort2(j,p[1]) in net for j in g.N if j not in p)}


def inspect():
    space = o.space()
    require(count((3,)*8,7)==space['total'],'independent count differs')
    # Hand-labelled topology representatives including the first real visit.
    sample = [g.edges(zip(range(7),range(1,8))),
              g.parse(['FG','BF','AF','GH','CG','DE','BE'],'ABCDEFGH')]
    for links in sample:
        key = o.tag(links)
        direct=set(links)
        via=relays(direct)
        jobs = {j:set(o.unpack(int(j))) for j in space['requests']}
        automorphisms = 40320//space['classes'][key]
        for j in list(jobs)[::6]:
            observed=Counter()
            for perm in permutations(g.N):
                requests={g.sort2(perm[i],perm[k]) for i,k in jobs[j]}
                observed[len(requests&direct)*2+len(requests&via)]+=1
            recorded={int(score):n*automorphisms for score,(n,q) in
                      space['requests'][j][key].items()}
            require(observed==recorded,'different reassignment scores')
    return len(sample),len(list(jobs)[::6])


def report():
    space = o.space()
    rows = [(b,r,interval(b,r,'A'),interval(b,r,'B')) for b,r in w.PAIRS]
    by = Counter(u['best']-v['best'] for b,r,u,v in rows)
    signs = Counter(''.join(i for i,k in zip('+=-',('win','tie','loss')) if v[k])
                     for b,r,x,y in rows for v in (x,y))
    require(sum(signs.values())==48 and sum(by.values())==24,'bad margins')
    lines = ['# 还没问下一位，计分已经决定了多少','',
        '[事前方案](PLAN.md) · [穷举程序](oracle.py) · [可重算的完整分布](space.json)','',
        '以下全部是环境的性质。只用了已经固定的两批需求，没有用一位访客的选择。计算时最早几位排线已经封存。','',
        f"在 28 个无向站对中选 7 个，每站最多 3 条，有 **{space['total']:,}** 种合法安装。"
        f"取消站名、消去重复排列，剩 **{len(space['classes'])}** 种形状。包括不连通、有孤立点的情况。"
        '对每种形状，在任一批业务上穷举全部 40,320 个名称对应。因图本身的对称性，有些排法相当于同一组线，每一组线的重复倍数在同一个形状内恒定。','',
        f"24 对业务里，原图能拿到的最高分比重接图多 2 分的有 {by[2]} 对，多 1 分的有 {by[1]} 对，"
        f"上限相同的有 {by[0]} 对，反向为 {sum(n for d,n in by.items() if d<0)} 对。"
        '因此只偏爱原图不等于能区分每件东西的来源。两边的七线实物要分别比较，另列上限相同的对照。这个分组在看到分数分布后提出。','',
        '## 假如每个人都能拿到自己的最高分','',
        f"在 48 个位置中，有 {signs['+']} 个的所有满分答案都会严格偏向自己的需求。有 {signs['=']} 个的所有满分答案都打平。"
        f"还有 {signs['=-']} 个连一个严格偏向自己的满分答案都没有，却能打平或偏向另一批。"
        '一件物体能在出生地拿到满分，不保证它在别处不能得更多。','',
        '下表左侧为原图 A，右侧为重接图 B。每组先列当前最高分、拿到最高分的不同无名形状数，再按每一种有名的满分安装，算其去名后在两批业务上的最高分。顺序为偏自己 / 平 / 偏另一批。它们是可行解数量，不能当作来访次数。','',
        '| 地块与种子 | A 上限 | 形状 | A 的满分安装 | B 上限 | 形状 | B 的满分安装 |',
        '|---|---:|---:|---|---:|---:|---|']
    for b,r,u,v in rows:
        lines.append(f"| {b}-{r} | {u['best']} | {u['shapes']} | {format3(u)} | {v['best']} | {v['shapes']} | {format3(v)} |")
    lines += ['', '## 第 1 块地是一个反例','',
              '两个上限都是 17。在三个种子里，原图的 15 个满分解、重接图的 3 个满分解，去名以后都在各自的来源上严格占优。即使当事人完全没有保存历史的意图，逐分优化也会造出一件可以被观察者送回原处的东西。','',
              '## 复核','',
              '独立计数从一个顶点开始枚举连到哪些其他顶点，把余下容量排序后递归。总数与逐边穷举相同。另以一条长链和第一份实际作品为样本，固定线、转动需求，抽取五种需求各跑 40,320 次，对齐直达和中转给出的完整计数。主枚举固定需求、转动线。仅第二项独立抽查用到了已经发生的选择。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print('independent enumeration',inspect())
    if '--write' in sys.argv:
        PATH.write_text(report())
    else:
        require(PATH.read_text()==report(),'different rule analysis')
