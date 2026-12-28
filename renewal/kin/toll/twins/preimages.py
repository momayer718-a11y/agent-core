"""Note 332. How many immediate predecessors agree with an identical input to V?"""
from collections import Counter,defaultdict
from itertools import permutations
from fractions import Fraction
import sys

from . import pages, readout as rd, successors as sc, symmetry, world as w
from .surface import dump,show,require


def compare(x,y):
    require(1<=len(x)==len(y)<=6,'wrong number of records')
    def same(lhs,rhs):
        return sum(a is not None and a==b for a,b in zip(lhs,rhs))
    counts=Counter(same(x,ys) for ys in permutations(y))
    left=Counter(z for z in x if z is not None)
    right=Counter(z for z in y if z is not None)
    expected=sum(Fraction(v*right[k],len(x)) for k,v in left.items())
    require(sum(k*v for k,v in counts.items())==sum(counts.values())*expected,'mean drift')
    require(max(counts)==sum((left & right).values()), 'unmatched overlap')
    return dict(n=len(x),distinct=len(set(x)),mixed=len(set(x))>1,
                fixed_guess=max(left.values(),default=0),
                observed=same(x,y),low=min(counts),high=max(counts),mean=str(expected),
                counts={str(n):v for n,v in sorted(counts.items())})


def collect(h,k):
    first=sc.normalized(h)
    nexts=sc.normalized(k)
    panels=defaultdict(list)
    transfers=w.handover(2,h)
    for b,t in w.order(2):
        if not t.endswith('V'):
            continue
        vid=w.key(b,t)
        u=k[vid]
        p=vid[:-1]
        a=first[p]
        v=nexts[vid]
        require(u['view']==w.next_view(transfers[vid]) and v['model']==w.model(b,2) and
                a['seed']==v['seed']==b and v['id']==vid, 'wrong handover')
        screen=(b,v['model'],show(u['view']))
        panels[screen].append(dict(id=p,old=a['zone'],new=v['zone'],a=a['result'],v=v['result'],
                  edge=a['edge'],old_top=a['top'],new_top=v['top'],
                  tried=[r['zone'] for r in a['attempts']]))
    parts=[]
    for (seed,model,_),items in sorted(panels.items()):
        items.sort(key=lambda r:r['id'])
        require(len({r['edge'] for r in items})==1,'unequal graphs')
        x=[r['old'] for r in items]
        y=[r['new'] for r in items]
        tested=set(x).union(*(r['tried'] for r in items))
        for r in items:
            r['outside']=r['new'] is not None and r['new'] not in x
            r['untried']=r['outside'] and r['new'] not in tested
        split={'X','Y'}<={r['a'] for r in items if r['old_top']}
        parts.append(dict(seed=seed,model=model,edge=items[0]['edge'],items=items,split=split,
                          outside=sum(r['outside'] for r in items),
                          untried=sum(r['untried'] for r in items),**compare(x,y)))
    require(sum(v['n'] for v in parts)==108,'missing V')
    return parts


def summarize(parts):
    return dict(screens=len(parts),**{t:sum(r[t] for r in parts) for t in
              ('n','mixed','split','observed','low','high','fixed_guess','outside','untried')},
              varying=sum(r['high']>r['low'] for r in parts),
              mean=str(sum(Fraction(r['mean']) for r in parts)))


def gather(h,k):
    parts=collect(h,k)
    groups=dict(all=summarize(parts),mixed=summarize([p for p in parts if p['mixed']]),
                opposite=summarize([p for p in parts if p['split']]),
                constant=summarize([p for p in parts if not p['mixed']]))
    return dict(groups=groups,panels=parts)


def note(d):
    g=d['groups']
    out=['# 后来人的答案能认出哪位前人','',
         '[提出时点](../../../../fieldnotes/332-same-now-again.md) · [计算](preimages.py) · [每份分组和每种配对的次数](preimages.json) · [同题多人的差异](REPLICAS.md)','',
         '只看 108 位 V。他们收到前人真实留下的图。种子、型号分配和屏幕文字全部相同才算同一张输入。不用撤线、装置或前人没有后继的资料。先算相同输入能否唯一指认刚才那位的分组，再看真实的 V 选哪一份。这里关心直接前人，包括没拿满分的人。','',
         '| 情形 | 输入数 | 人数 | 固定查表至多 | V 与直接前人相同 | 对调后最少 | 排列平均 | 最多 | 数量可变的输入 | V 不同于所有前人 | 连试算也没有 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,name in [('all','合计'),('constant','前人同一分组或单人'),('mixed','前人有不同分组'),
                     ('opposite','其中有满分的 X 和 Y')]:
        u=g[key]
        out.append(rd.tab([name,u['screens'],u['n'],u['fixed_guess'],u['observed'],u['low'],
                           f"{float(Fraction(u['mean'])):.2f}",u['high'],u['varying'],u['outside'],u['untried']]))
    out+=['','固定查表让观察者看完所有前人的交件，替每张输入选一份最常见的前人分组。并列随取。这是对本批已有记录事后查表的上限，预测未来没有这项保证。','',
          '后面几列固定 V 已经交过的答案，每张相同输入内穷举全部一一对应。原配对、最少、均值和最多均以完整分区相同为准，不把放弃算作同一分组。每人只用一次。均值只描述这种计数，不能当作另派新人的期望。','',
          '末两列的范围仅限于产生同一张输入的这批直接前人。前人都没交一个答案，并不排除更早的记录里有过它。','',
          '## 留下同一张图的不同前人','',
          '按第一段历史的端口名比较。前人和 V 均按位置编号顺序列出。','',
          '| 种子 | 新线 | 前人及分区 | V 及分区 | 原配对 | 最少 | 最多 |',
          '|---:|---|---|---|---:|---:|---:|']
    for p in d['panels']:
        if not p['mixed']:
            continue
        prev='、'.join(sc.link(q['id'],True)+' '+(q['old'] or '放弃') for q in p['items'])
        later='、'.join(sc.link(q['id']+'V')+' '+(q['new'] or '放弃') for q in p['items'])
        out.append(rd.tab([p['seed'],p['edge'] or '—',prev,later,p['observed'],p['low'],p['high']]))
    out+=['','第一次比较 R 和 M 时，同一个现在是特意装出来的。在这里从第一班全部交接中寻找自然汇合。相同的接线会让前人的分区差异在交接时消失，这条传递规则来自装置。哪些人接出了同一张图，才是访问的实际结果。','']
    return '\n'.join(out)


def files(h,k):
    d=gather(h,k)
    return {'PREIMAGES.md':note(d),'preimages.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
