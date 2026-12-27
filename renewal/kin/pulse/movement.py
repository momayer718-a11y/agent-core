"""Which individual actions reveal a distinction that no isolated score can reveal?"""
from array import array
from collections import Counter
from functools import lru_cache
from itertools import permutations
import json
import sys

from . import draw,world as w
from .surface import require,dump
from .optimum import write_files
from .. import oracle as o,graphs as g


@lru_cache(None)
def swaps():
    order={p:i for i,p in enumerate(permutations(g.N))}
    out={}
    for i,j in g.P:
        indexes=array('H')
        for p in order:
            q=list(p)
            q[i],q[j]=p[j],p[i]
            indexes.append(order[tuple(q)])
        require(all(indexes[indexes[t]]==t for t in range(len(order))),'not an involution')
        out[f'{i}{j}']=indexes
    return out


@lru_cache(200)
def trajectory(body,job):
    q=o.shape(body)
    tests=q+o.unpack(o.reach(o.pack(q)))
    mat=[[int(g.sort2(i,j) in job) for j in g.N] for i in g.N]
    scores=bytes(sum(mat[v[i]][v[j]] for i,j in tests) for v in permutations(g.N))
    return Counter(scores),{label:Counter(zip(scores,map(scores.__getitem__,ix)))
                            for label,ix in swaps().items()}


def distance(a,b):
    u=sum(a[k]-b[k] for k in a if a[k]>b[k])
    require(u==sum(b[k]-a[k] for k in b if b[k]>a[k]),'different margins')
    return u


def study():
    results=[]
    for group in json.loads(draw.SOURCE.read_text()):
        for trial in group['identical']:
            n=group['block']
            key=(n,trial['i'],trial['j'],trial['code'])
            (a,x),(b,y)=[trajectory(key[-1],g.edges(trial[k])) for k in ('left','right')]
            require(a==b=={int(s):number for s,number in trial['hist'].items()},'different score frequency')
            tv={k:distance(x[k],y[k]) for k in x}
            prefixes={k:sum(x[k][p] for p in x[k] if not y[k][p])+
                      sum(y[k][p] for p in y[k] if not x[k][p]) for k in x}
            pooled=distance(sum(x.values(),Counter()),sum(y.values(),Counter()))
            record=dict(key=key,move=tv,exclusive=prefixes,pooled=pooled)
            if key==draw.EXAMPLE:
                p=w.pairing(1)
                for label,data in [('A',x),('B',y)]:
                    for scores in data.values():
                        require(sum(scores.values())==40320,'not all assignments')
                    require([[data['25'][i,j] for j in p['values']] for i in p['values']]==p['raw'][label],
                            'unmatched task matrix')
                require(not tv['01'] and not tv['24'] and tv['25']==2336 and tv['02']==2040,
                        'changed example')
                require(x['25'][14,8]==32 and y['25'][14,8]==0 and
                        x['25'][14,6]==0 and y['25'][14,6]==16,'path drift')
                require(not (x['25'].keys()^y['25'].keys())-{(6,14),(14,6),(8,14),(14,8)},
                        'extra exclusive transition')
            results.append(record)
    return results


def summary(rows):
    return dict(pairs=len(rows),some=sum(max(z['move'].values())>0 for z in rows),
        fixed=sum(z['move']['25']>0 for z in rows),pooled=sum(z['pooled']>0 for z in rows),
        any_unique=sum(max(z['exclusive'].values())>0 for z in rows),
        separate=sum(v>0 for z in rows for v in z['move'].values()),
        unique=sum(v>0 for z in rows for v in z['exclusive'].values()))


def note(data):
    s=summary(data)
    ex=next(z for z in data if tuple(z['key'])==draw.EXAMPLE)
    lines=['# 两次读数之间，究竟要留下什么','',
           '[五十套选择前提](../../../fieldnotes/157-opaque.md) · [逐项动作](movement.json) · [重建](movement.py)','',
           '以下是额外的全排列实验。对象是 50 个“世界对与身体”组合，来自 42 对不同的图，**没有计作人的新选择**。每一组都已经验证，在同一副身体上只看一次总分，两边的概率表逐分一样。','',
           '## 记得两次，和记得哪两次相连，是不同的条件','',
           '固定第 5 块地第 18、21 号图和一对加两个三角形。起初均匀随机安装，交换指定插口的机器，最后只读前后得分，不留机器名称。下表给出如果两个世界先验各一半、提前知道两套概率表，仅看一次相连的读数，最理想能猜对的比例。','',
           '| 做了什么 | 成对分布的总变差距离 | 最佳单次辨别率 |',
           '|---|---:|---:|','| 两次各自重排，或忘了配对只保留两份完整边缘分布 | 0 | 50% |',
           '| 不交换，读同一个分数两次 | 0 | 50% |']
    for label,title in [('01','同一条线交换 0、1'),('24','同一三角形内交换 2、4'),
                        ('02','在独立的一对和三角形间交换 0、2'),('25','跨三角形交换 2、5')]:
        v=ex['move'][label]
        lines.append(f'| {title} | {v} / 40,320 | {50+50*v/40320:.2f}% |')
    lines += [f"| 随机选 28 个交换之一，不记录选了哪个 | {ex['pooled']} / 1,128,960 | "
              f"{50+50*ex['pooled']/1128960:.2f}% |",'',
              '总变差距离是把两张联合概率表逐格相减、取绝对值相加再除二。若只观察一次，逐格挑概率较高的那个来源，等先验的最优正确率为 (1 + 总变差距离) / 2。这里的“最佳”不是来访者的能力。','',
              '把 2 和 5 对换后，14 到 8 在第一张图出现 32 次，在第二张为 0。14 到 6 在第二张图出现 16 次，第一张为 0。两个反向过程同样成立。包含这四种独有结果的总概率，在两个世界等可能时只有 96 / 80,640，约 0.119%。撞上时能单独判别，不代表随便看一眼就很容易。','',
              '正式追加的配货使用整张表，并随机打乱类别名，和从两个已知分布中只抽一次的问法不同。共同打乱组用一次有限样本置换，不保证每格独立，只保证两组收到同表和精确边缘合计。','',
              '## 对所有 50 个组合，把 28 种对调全部再试一遍','',
              f"固定交换 2、5 时，{s['fixed']}/50 组从完全同分布变成不同。允许为每一组选择不同的动作，"
              f"{s['some']}/50 组至少有一种动作有用。其中 {s['any_unique']}/50 组出现过仅一边可能发生的前后组合。"
              f"若随机选交换动作并忘掉选择，仍有 {s['pooled']}/50 组能在分布上分开。",'',
              f"合计 1,400 种情形，分布有别 {s['separate']} 种，出现独有组合 {s['unique']} 种。"
              '相同身体的不同动作可能因对称而完全等价，不能把它们当成独立抽样。','',
              '下表编号沿用同度数图按换名规范形排序，从 0 起。身体一列是七条无向线。可分动作列为能让联合分布不同的交换数量。固定与最强列的分母都是 40,320。','',
              '| 块 | 图序 | 身体 | 可分动作 | 固定 2、5 | 最强 |',
              '|---:|---|---|---:|---:|---:|']
    for z in data:
        b,i,j,code=z['key']
        k=z['move']
        lines.append(f"| {b} | {i}、{j} | {code} | {sum(n>0 for n in k.values())} | {k['25']} | {max(k.values())} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    rows=study()
    print(summary(rows))
    write_files({'MOVEMENT.md':note(rows),'movement.json':dump(rows)+'\n'},'--write' in sys.argv)
