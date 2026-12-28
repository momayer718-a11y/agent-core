"""Exact upper envelopes as a fraction of observed association replaces independence."""
from fractions import Fraction as Q
from itertools import combinations
import sys

from . import optimum as opt, slack, shuffle, world as w
from .surface import require,dump


def line(grid):
    n=sum(map(sum,grid))
    columns=list(map(sum,zip(*grid)))
    return [[(sum(row)*c,n*t-sum(row)*c) for t,c in zip(row,columns)] for row in grid]


def grid_at(lines,x):
    p,q=x.numerator,x.denominator
    return [[offset*q+slope*p for offset,slope in row] for row in lines]


def change(lines):
    for row in lines:
        for (a,b),(c,d) in combinations(row,2):
            if b==d:
                continue
            point=Q(c-a,b-d)
            if not 0<point<1:
                continue
            if all(a+point*b>=v+point*m for v,m in row):
                yield point


def state(inputs,targets,x):
    grids=[grid_at(row,x) for row in inputs]
    require(list(map(sum,grids[0]))==list(map(sum,grids[1])) and
            list(map(sum,zip(*grids[0])))==list(map(sum,zip(*grids[1]))),'marginal drift')
    u,v=[opt.free(j)['forms'] for j in grids]
    scores=[[slack.margin(t,here,there) for t in values] for (values,here,there)
            in [(u,*targets),(v,*targets[::-1])]]
    separated=not bool(set(u)&set(v))
    own=all(min(group)>0 for group in scores)
    possible=all(max(group)>0 for group in scores)
    require(not own or separated,'inconsistent shape sets')
    return dict(forms=[[opt.label(t) for t in options] for options in (u,v)],
                split=separated,both=own,possible=possible)


def run(a,b):
    lines=[line(grid) for grid in (a,b)]
    goals=[opt.free(grid)['forms'] for grid in (a,b)]
    points=sorted(set(change(lines[0]))|set(change(lines[1]))|{Q(0),Q(1)})
    data=[]
    for j,lo in enumerate(points):
        data.append(dict(start=str(lo),end=str(lo),closed=True,**state(lines,goals,lo)))
        if j+1<len(points):
            hi=points[j+1]
            data.append(dict(start=str(lo),end=str(hi),closed=False,**state(lines,goals,(lo+hi)/2)))
    require(not data[0]['split'] and data[-1]['forms']==[[opt.label(x) for x in g] for g in goals],
            'endpoint')
    return data


def stamp(x):
    p=Q(x)
    return f'{x}（{100*float(p):.2f}%）' if p not in (0,1) else f'{100*int(p)}%'


def ranges(data,test):
    out=[]
    for z in data:
        if not z[test]:
            continue
        if out and out[-1][1]==z['start'] and (out[-1][-1] or z['closed']):
            out[-1][1]=z['end']
            out[-1][-1]=z['closed']
        else:
            out.append([z['start'],z['end'],z['closed'],z['closed']])
    return out


def display(bounds):
    out=[]
    for a,b,l,r in bounds:
        if a==b:
            out.append('{'+a+'}')
        else:
            out.append(('[' if l else '(')+a+', '+b+(']' if r else ')'))
    return '、'.join(out) or '无'


def compute():
    out={}
    for b in shuffle.GROUPS:
        a=w.pairing(b)['raw']
        records=run(a['A'],a['B'])
        out[str(b)]=dict(rows=records,**{k:ranges(records,k) for k in ('split','both','possible')})
    return out


def note(z):
    out=['# 把两个时刻的联系一点点放回去','',
         '[原来的问题](../../../fieldnotes/188-portion.md) · [精确转折点与最优形状](mixtures.json) · [算法](mix.py)','',
         't=0 时两次独立，t=1 是原始对应。设 T 是实际计数，I 是行合计乘列合计再除以总数 40,320。每格采用 tT + (1−t)I，所有行合计、列合计和总数严格固定。此处的 t 表示这个指定混合模型的权重，不是实际删掉了几条记录，也不是记忆的百分数。','',
         '只考虑不限容量。每行每格的收益随 t 线性变化，只有同一行里两个候选成为并列第一时，最优解才可能改变。逐行找出所有这样的交点，检查两端、每个交点及相邻交点之间的区间。分数按同一分母放大为整数，平局保留全部最优动作。','',
         '| 素材 | 两边必然不同 | 两边都必然偏向原侧 | 存在各自偏向原侧的最优动作 |',
         '|---|---|---|---|']
    for b,q in z.items():
        out.append('| '+b+' | '+' | '.join(display(q[k]) for k in ('split','both','possible'))+' |')
    out+=['','方括号包含端点，圆括号不包含。不同指两张表的最高分行动去名后没有共同形状。原侧指与各自 t=1 的最优集合距离更小。第 7 组在完整对应时最优形状集合相同，因而无论中间怎样变化都不可能有严格的原侧。','',
          '每个比例是观察者对一张表的计算。实际来访只用各自的原始表或一次具体随机配对，没有被发过以下中间任务。']
    for k,q in z.items():
        out+=['',f'## 素材 {k}','','| t | A 的可能形状 | B 的可能形状 | 必然分开 | 必然各偏自己 |',
              '|---|---|---|---|---|']
        for row in q['rows']:
            period=(stamp(row['start']) if row['closed'] else
                    '('+row['start']+', '+row['end']+')')
            a,b=[' 或 '.join(values) for values in row['forms']]
            out.append(f"| {period} | {a} | {b} | {'是' if row['split'] else '否'} | {'是' if row['both'] else '否'} |")
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    z=compute()
    for k,t in z.items():
        print(k,len(t['rows']),display(t['split']),display(t['both']))
    opt.write_files({'mixtures.json':dump(z)+'\n','MIX.md':note(z)},'--write' in sys.argv)
