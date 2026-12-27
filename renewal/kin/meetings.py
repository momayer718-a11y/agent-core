"""Forget endpoints. Recoverability inside the entire *known* legal catalogue only."""
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import combinations,permutations,product
import json
import sys

from . import graphs as g, oracle as o, readout as rr, world as w
from .surface import dump,require


SLOTS=tuple(range(7))
ALL=tuple(combinations(SLOTS,2))


def meet(cable):
    require(len(cable)==7,'expected seven wires')
    return tuple((i,j) for i,j in ALL if set(cable[i]) & set(cable[j]))


def degree(graph):
    return tuple(sum(i in edge for edge in graph) for i in SLOTS)


@lru_cache(None)
def label(graph):
    """All degree-respecting renamings; missing vertices are still counted."""
    d=degree(graph)
    cells=[tuple(i for i in SLOTS if d[i]==k) for k in sorted(set(d))]
    return min(g.rename(graph,{vertex:n for n,vertex in enumerate(sum(mapping,()))})
               for mapping in product(*(permutations(slot) for slot in cells)))


def code(graph):
    return '.'.join(f'{i}{j}' for i,j in label(graph))


def fewer(graph,edge):
    return tuple(q for q in graph if q!=edge)


def reader(choices):
    outcomes=defaultdict(list)
    for shape in choices:
        for key in set(choices[shape]):
            outcomes[key].append(shape)
    return {k:sorted(v) for k,v in sorted(outcomes.items())}


def uses(kinds):
    different=[]
    prefers=[]
    links=[]
    for b,r in w.PAIRS:
        u,v=o.details(b,r,'A')
        jobs=[[o.ceiling(col,k) for col in [u,v]] for k in kinds]
        links.append(dict(b=b,r=r,top=jobs))
        if len({rr.sign(x-y) for x,y in jobs})>1:
            prefers.append([b,r])
        for i in range(2):
            if len({z[i] for z in jobs})>1:
                different.append(w.key(b,r,'N','AB'[i]))
    return dict(kinds=kinds,markets=different,prefers=prefers,links=links)


def analyze():
    catalogue=sorted(o.space()['classes'])
    samples=json.loads((w.HERE/'routes.json').read_text())['items']
    counts=Counter(v['kind'] for v in samples)
    require(len(catalogue)==66 and set(counts)<=set(catalogue) and len(samples)==48,'catalogue')
    meets={k:meet(o.shape(k)) for k in catalogue}
    keys={k:code(v) for k,v in meets.items()}
    deg={k:''.join(map(str,sorted(degree(v)))) for k,v in meets.items()}
    erased={k:[code(fewer(v,e)) for e in v] for k,v in meets.items()}
    full=reader({k:[v] for k,v in keys.items()})
    degrees=reader({k:[v] for k,v in deg.items()})
    weak=reader(erased)
    collisions=[uses(group) for group in full.values() if len(group)>1]
    rows=[]
    for k in catalogue:
        x=[weak[t] for t in erased[k]]
        others=set.union(*(set(y) for y in x))-{k}
        n=sum(len(y)==1 for y in x)
        require(len(x)>0 and all(k in y for y in x),'lost original')
        require(all(deg[t]==deg[k] for t in full[keys[k]]),'degree paradox')
        rows.append(dict(kind=k,n=counts[k],visits=sorted(q['id'] for q in samples if q['kind']==k),
                         meets=meets[k],key=keys[k],degree=deg[k],known=len(full[keys[k]])==1,
                         counts_only=len(degrees[deg[k]])==1,robust=n==len(x),some=n>0,
                         restored=n,total=len(x),erased=erased[k],competitors=sorted(others),
                         idle=g.degree(o.shape(k)).count(0)))
    stats={}
    for cat,weight in [('legal',lambda z:1),('visits',lambda z:z['n']),
                       ('seen',lambda z:int(z['n']>0))]:
        stats[cat]={name:sum(weight(z)*z[name] for z in rows) for name in
                    ('known','counts_only','robust','some','restored','total')}
        stats[cat].update(n=sum(weight(z) for z in rows),
                          isolated=sum(weight(z) for z in rows if z['idle']))
    return dict(rows=rows,stats=stats,full=full,degrees=degrees,weak=weak,collisions=collisions)


def note(data):
    out=['# 去掉所有站，只留下线与线之间的相遇','',
         '[事先提出的问题](../../fieldnotes/165-no-ends.md) · [合法形状全集](RULES.md) · [逐次相遇和所有候选](meetings.json) · [计算](meetings.py)','',
         '原来有八站七线，每站最多三线。把站删掉，改成七个点。两条旧线在同一站出现过，就在两个新点间画一条边。七个点也都改名。比较完整相遇图、仅保留七个相遇次数、以及知道丢过一次相遇却不知道哪一条三种读法。候选始终是全部 66 种。即使观察者在现场只见过其中 13 种，也不准先删掉没见过的解。','',
         '| 范围 | 件数 | 完整时唯一 | 只剩次数唯一 | 任删一次仍唯一 | 至少一种删法唯一 | 删后唯一 / 所有删法 | 有孤站 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,name in [('legal','所有合法形状'),('seen','现场不同形状'),('visits','按实物逐件计')]:
        z=data['stats'][key]
        out.append(f"| {name} | {z['n']} | {z['known']} | {z['counts_only']} | {z['robust']} | {z['some']} | {z['restored']} / {z['total']} | {z['isolated']} |")
    out+=['','同一形状的对称删法逐条计入，解码时每个候选只计一次。分母按相遇条数加权，不能解释成独立事件的概率。最后一种读者知道恰好缺一条，因此与只拿到完整图的读者拥有不同先验。','',
          '## 完整相遇也分不出的所有歧义','',
          '每组中所有候选产生同一张相遇图。将它们分别放入原来的 48 批需求，先让每件都用最佳安装。末列比较它更适合哪一侧，平局也计作一种取向。','',
          '| 全部候选 | 涉及实物 | 最高分不同的批数 / 48 | 取向不同的配对数 / 24 |',
          '|---|---:|---:|---:|']
    counts={z['kind']:z['n'] for z in data['rows']}
    for q in data['collisions']:
        tag='、'.join(chr(96)+k+chr(96) for k in q['kinds'])
        out.append(f"| {tag} | {sum(counts[k] for k in q['kinds'])} | {len(q['markets'])} | {len(q['prefers'])} |")
    out+=['','## 按现场实物复查','',
          '线码的每个两位数是一条边。相遇码也先规范换名，点号只标记分隔。最后一列计算对原图逐条删去一次后，可以同样少一次相遇而混进来的其他原形总数。','',
          '| 七线形状 | 现场数 | 无名相遇图 | 完整候选数 | 只看次数的候选数 | 删一次仍唯一 | 可能混入 |',
          '|---|---:|---|---:|---:|---:|---:|']
    for v in sorted(data['rows'],key=lambda z:-z['n']):
        if not v['n']:
            continue
        a=len(data['full'][v['key']])
        b=len(data['degrees'][v['degree']])
        out.append(f"| [{v['kind']}](live/{v['visits'][0]}.md) | {v['n']} | {v['key']} | {a} | {b} | {v['restored']}/{v['total']} | {len(v['competitors'])} |")
    out+=['','## 什么东西还在外面','',
          '读者知道八站七线、每站最多三条，还知道记录中只存在一种约定的缺失。如果连总站数都不知道，额外加任意多座不接线的站不会改变一条相遇记录。因而“唯一”以这些限制为条件。此处只是观察者对可行解的计算，没有给新来访者这个尺子，也不说明它想恢复自己。','']
    return '\n'.join(out)


if __name__=='__main__':
    data=analyze()
    print(dump(data['stats']))
    print('collisions',len(data['collisions']))
    rr.write_files({'meetings.json':dump(data)+'\n','MEETINGS.md':note(data)},'--write' in sys.argv)
