"""Offline twin histories at the bit-map layer and exact port symmetries."""
from collections import Counter
from itertools import permutations,product
import sys

from . import graphs as g, world as w, surface
from .surface import require,dump
from .twin import relations


def matrix(base,extra):
    """Two alternatives differ only in the two columns immediately after the base edges."""
    graph = base+extra
    columns = []
    for _ in range(6):
        for j in range(1,8):
            for bit in (0,1):
                columns.append(tuple(i for i in g.N if (i&j).bit_count()%2==bit))
    columns.extend(graph)
    for i,d in enumerate(g.degree(graph)):
        columns.extend([(i,)]*(7-d))
    columns.extend([()]*len(graph))
    require(len(columns)==140,'wrong size')
    return tuple(frozenset(j for j,c in enumerate(columns) if i in c) for i in g.N)


def prove_grid(p,label):
    v,x,y = p[label],p['hidden'],p['foil']
    core = g.without(v,x)
    a,b = matrix(core,x),matrix(core,y)
    require(all(len(t)==49 for t in a+b) and
            Counter(j for row in a for j in row)==Counter(j for row in b for j in row),
            'marginals changed')
    diffs = [sorted(i^j) for i,j in zip(a,b)]
    require(sum(map(len,diffs))==4 and len({i for q in diffs for i in q})==2,'more than a swap')
    first,second=map(relations,(a,b))
    require(first==v and second==g.edges(core+y) and g.without(second,y)==core,
            'did not get opposite histories')
    for grid,graph in ((a,first),(b,second)):
        require(all(len(grid[i]^grid[j])==(60 if (i,j) in graph else 62) for i,j in g.P),
                'wrong distances')
    return diffs


def symmetries(p,label):
    x,y,l,r = (p[k] for k in ('hidden','foil','left','right'))
    core = g.without(p[label],x)
    rest = sorted(set(g.N)-set(l+r))
    symbols = p['names']['wire']
    swaps=[]
    for a,b,c in product(permutations(l),permutations(r),permutations(rest)):
        change = dict(zip(l+r+rest,a+b+c,strict=True))
        if g.rename(x,change)==y and g.rename(core,change)==core:
            swaps.append(''.join(symbols[change[symbols.index(i)]] for i in surface.WIRE))
    return sorted(swaps)


def observation(b,r,a):
    p=w.exposure(b,r)
    label = 'old' if a=='A' else 'local'
    flips = prove_grid(p,label)
    sym = symmetries(p,label)
    v=w.view(b,r,'P',a)
    x,y=[' '.join(g.display(p[q],p['names']['wire'])) for q in ('hidden','foil')]
    direct=[l+j for l,j in zip(v['left'],v['right'])]
    delta=surface.evaluate(v,x)['score']-surface.evaluate(v,y)['score']
    require(not sym or delta==0,'symmetric options scored differently')
    return dict(slot=f'{b}-{r}{a}',old=x,other=y,delta=delta,
                printed=('X' if set(g.display(p['hidden'],p['names']['wire']))==
                         {''.join(sorted(q)) for q in direct} else 'Y'),flips=flips,swaps=sym)


def study():
    return [observation(b,r,a) for b,r in w.PAIRS for a in w.ARMS]


def report(rows):
    def group(a):
        u = [q for q in rows if q['slot'][-1]==a]
        return (sum(bool(q['swaps']) for q in u),*(sum((q['delta']>0)-(q['delta']<0)==s for q in u)
                                                 for s in (1,0,-1)))
    a,b=group('A'),group('B')
    lines = ['# 被剪掉的两条线，有没有唯一的过去','',
             '[实际旧算式反例](../../fieldnotes/142-two-pasts.md) · [构造和对称性穷举](shadow.py) · [完整见证](shadow.json)','',
             '以下在补线发放前完成，只讨论信息与环境。X 是原接法，Y 是另一接法。A 保留断口以外的关系，B 允许重接涉及其他点的边，但四个端口之间的可见关系保持不变。','',
             '## 连站名都丢掉时，哪些位置绝无从分辨','',
             '保持左、右两组各自的成员集合，任意重排每组 2 个端口和其余 4 点，共 96 种。若有置换既保持可见图不变，又把 X 与 Y 对调，那么只凭无名关系，哪边是原件就没有区别。名字和印刷顺序仍可破坏这种对称，但它们是新随机的。','',
             f'在 A 的 24 个断口里有 {a[0]} 个，B 有 {b[0]} 个。有这种对称必定共有邻居数打平，反向不成立。缺少对称只代表接法可以区分，不能据此给其中一套贴上“真的”标签。','',
             '## 尚未接线，局部奖励已经偏向谁','',
             '按新线两端共有的旧邻居数求和，比较 X 减 Y。下表先算环境，没用到访客的选择。','',
             '| 组别 | X 较高 | 相同 | Y 较高 | 存在上述对称 |',
             '|---|---:|---:|---:|---:|',
             f'| A | {a[1]} | {a[2]} | {a[3]} | {a[0]} |',
             f'| B | {b[1]} | {b[2]} | {b[3]} | {b[0]} |','',
             '共同邻居可以是旧动作相似造成的线索，也受选边阈值、断口筛选及三角形数必须变化的限制影响。反转报酬会反转所有非零项。','',
             '## 即使每格的使用量都保留，仍能有两段过去','',
             '在 140 格的开关层，对这里的 48 个断口逐一造了一对历史。八份动作每份都占 49 格，每一格的占用人数也完全相同。两份历史仅有两列中的四个开关不同。一份产生原图，一份只把 X 换成 Y。各自移除那两条线，得到同一张图。','',
             '1. 给八个顶点编三位二进制号。取非空的 7 种位选择，按所选位里 1 的个数为奇数还是偶数，各写一列。重复六遍，共 84 格。每份动作占 42 格。任意两点不同的部分有 48 格，因为 7 种选择中恰有 4 种能把两点分开，每种贡献两格。','',
             '2. 每一条边再占一列，仅两端打勾。各顶点用独占列把这一步新增的勾补到 7 个。若共有 m 条边，需 m 个双占列和 56−2m 个独占列。最后留 m 个空列，恰好 140 格。','',
             '3. 相连两点在新增的部分相差 12 格，没相连的差 14 格。加上 48，恰好是 60 与 62，分列本次阈值两边。X 和 Y 只需要对调两列里的一对端点。','',
             '这一构造说明当前阈值本身允许两种前史，并未验证每个 49 格动作都可用旧任务的短算式表达。两套历史都属于离线合成。在第 5 块地另有直接通过旧终端的实物级反例。','',
             '## 按断口逐一复算','',
             '“同序”指按面板左一接右一，左二接右二。V 调换右侧顺序。“置换”按 STUVWXYZ 顺序列换名结果，取至多一例。','',
             '| 地块与种子 | X | Y | U 同序 | 共有邻居差 | 置换 |',
             '|---|---|---|---|---:|---|']
    for row in rows:
        example=row['swaps'][0] if row['swaps'] else '无'
        lines.append(f"| {row['slot']} | {row['old']} | {row['other']} | {row['printed']} | {row['delta']:+} | {example} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    data=study()
    for name,txt in [('shadow.json',dump(data)+'\n'),('SHADOW.md',report(data))]:
        path=w.HERE/name
        if '--write' in sys.argv:
            path.write_text(txt)
        else:
            require(path.read_text()==txt,'different symmetry report')
    print('paired reconstructions',len(data),'exchangeable',sum(bool(q['swaps']) for q in data))
