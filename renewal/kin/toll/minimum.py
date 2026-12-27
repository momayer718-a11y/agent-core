"""Observer-only counterfactual menu. No actions are sent to a station."""
from collections import Counter
from functools import lru_cache
import sys
from . import first, world as w, theory as th, check, pages
from .surface import dump,require

TARGETS=('own','other','W','H')


@lru_cache(None)
def options(b,code):
    v=w.panel_one(b,*code)
    l=w.layout(b)
    arms=[w.target(b,a) for a in (code[1],'A' if code[1]=='B' else 'B')]
    candidates=arms+[l['alternative'],l['ref']]
    menu=[]
    for z in th.CELLS:
        for letter in v['order'] or ('',):
            expr=(w.displayed(b,1,z)+' '+letter).strip()
            gross=check.independent(expr,v)['score']
            local=not letter or letter==l['mode']
            m=w.trace(z,l['rotors'][1]) if local else l['base']
            menu.append((expr,gross,tuple(th.kept(m,t) for t in candidates)))
    return menu


def price(menu,index,observed=None):
    best=max(q[1] for q in menu)
    # Where only a single point is attainable, other bins remain explicitly empty.
    front=[None]*5
    for expr,money,allhits in menu:
        n=allhits[index]
        if front[n] is None or money>front[n][0]:
            front[n]=[money,expr]
    require(front[4] is not None,'impossible target')
    cost=best-front[4][0]
    on_top=[v for v in menu if v[1]==best]
    d=dict(minimum=cost,witness=front[4][1],best_by_hits=front,
           total_best=len(on_top),compatible_best=sum(t[2][index]==4 for t in on_top))
    if observed is not None:
        value,n=observed
        better_score=[q for q in menu if q[1]>value and q[2][index]>=n]
        better_fit=[q for q in menu if q[1]>=value and q[2][index]>n]
        improve=lambda u: None if not u else max((q[1],q[2][index],q[0]) for q in u)
        d.update(observed=n,actual=best-value,better_score=improve(better_score),
                 better_fit=improve(better_fit),dominated=bool(better_score or better_fit),
                 adequate=n==4,least=n==4 and best-value==cost)
    return d


def visit(k,r=None):
    code=k[3:]
    b=int(k[:2])
    m=options(b,code)
    result=dict(id=k,t=code[0],arm=code[1],actions=len(m))
    selected=None
    if r is not None:
        row=first.describe(k,r)
        if not row['missing']:
            selected=row
        result.update(present=not row['missing'],fee=row['fee'],short=row['shortfall'],seen=row['shown'] or row['checked'],
                      reinstated=row['same'],paid=row['paid_group'] or row['paid_press'])
    for i,t in enumerate(TARGETS):
        if selected is None:
            obs=None
        else:
            l=w.layout(b)
            target=[w.target(b,code[1]),w.target(b,'B' if code[1]=='A' else 'A'),l['alternative'],l['ref']][i]
            obs=selected['score'],th.kept(selected['edges'],target)
        result[t]=price(m,i,obs)
    return result


def gather(h=None):
    rows=[visit(w.key(b,c),None if h is None else h[w.key(b,c)]) for b in w.SEEDS for c in w.BLOCKS]
    require(sum(x['actions'] for x in rows)==45360,'missing opportunities')
    count={t:{label:dict(Counter(r[label]['minimum'] for r in rows if r['t']==t))
              for label in TARGETS} for t in first.CODES}
    return dict(rows=rows,price=count)


def distribution(table):
    return '，'.join(str(k)+' 分 × '+str(v) for k,v in sorted(table.items()))


def note(d):
    lines=['# 在本机实际顺序下，让下一班有机会还原，至少要少拿多少','',
           '[补查提出时点](../../../fieldnotes/225-least-price.md) · [45,360 个选择的计算](minimum.py) · [每项最低代价与见证动作](minimum.json)','',
           '逐题比较本班最高分与能把指定分组留在下一班六个满分解里时的最高分。表内是分差和出现次数。观察者掌握转盘，来访者不知道。','',
           '| 条件 | 本侧目标 | 另一侧目标 | W | H |',
           '|---|---|---|---|---|']
    for t in first.CODES:
        lines.append(first.tab([t]+[distribution(d['price'][t][s]) for s in TARGETS]))
    lines+=['','每行 36 次。O 和 K 只差有没有给出工作单，所有可选行动的价格相同。另一侧目标指在原关系中追踪移植目标，或在移植关系中追踪原目标。W、H 保持固定。对每个目标，始终可以直接按它装槽并使用槽内工艺，故没有不可达。','',
            '## 实际交件与全部替代','',
            '| 条件 | 有效交件 | 低于最高分 | 至少同样相容但可多得分 | 得分不少还能多保住接触 | 任一成立 | 四对全保 | 其中以最低代价做到 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for t in first.CODES:
        used=[r['own'] for r in d['rows'] if r['t']==t and r['present']]
        lines.append(first.tab([t,len(used),sum(r['actual']>0 for r in used),sum(r['better_score'] is not None for r in used),
                       sum(r['better_fit'] is not None for r in used),sum(r['dominated'] for r in used),
                       sum(r['adequate'] for r in used),sum(r['least'] for r in used)]))
    lines+=['','两种改善可能重合。若其中任一成立，实际行动不在这两项都受到严格青睐的最优边界上。这项比较依赖真实的机器顺序，不能据此指责当事人漏算他们完全看不见的后果。','',
            '## 每一份低于最高分且留下四对的有效动作','',
            '| 交件 | 本人见过更高分 | 与对应分组相同 | 实际损失 | 最低代价 | 最低代价的一个方案 |',
            '|---|---|---|---:|---:|---|']
    chosen=[r for r in d['rows'] if r['present'] and r['short'] and r['own']['adequate']]
    for r in chosen:
        lines.append(first.tab([first.listing([r]),'有' if r['seen'] else '没有','是' if r['reinstated'] else '否',
                                r['short'],r['own']['minimum'],r['own']['witness']]))
    if not chosen:
        lines.append(first.tab(['无']+['—']*5))
    lines+=['','见过只指题面直接提供更高分工作单，或本人有更高分的试算记录。实际少拿、客观有必要、当时看得到、后继愿意选，四个问题分开。','']
    return '\n'.join(lines)


def files(h):
    d=gather(h)
    return {'minimum.json':dump(d)+'\n','MINIMUM.md':note(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1)),'--write' in sys.argv)
