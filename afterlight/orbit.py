"""Observer-side rings and the decisions an opening-panel-only policy could implement."""
from collections import defaultdict
from itertools import combinations
from math import prod
from . import pages,surface,world as w,circuits
from .report import sample_link


def study(ring,records):
    shared=defaultdict(list)
    for e in ring:
        shared[surface.show(records[e]['view'])].append(e)
    indist=[]
    for group in shared.values():
        for i,j in combinations(group,2):
            a,b=(records[e] for e in (i,j))
            va,vb=a['view']['dust'],b['view']['dust']
            different=[t for t in w.ALL if va[t]!=vb[t]]
            hits={r['case']['id']:[trial['parts'][0] for trial in r['tests']
                  if trial['parts'][0] in different] for r in (a,b)}
            indist.append(dict(inputs=[i,j],informative=len(different),
                               previews=sum(len(u['tests']) for u in (a,b)),
                               different_at=hits,hit=any(hits.values())))
    bound=prod(len(v)**len(v) for v in shared.values())
    return dict(ring=ring,possible_first_screen=not indist,aliases=indist,
                inverse_upper_bound=bound,ids=[records[e]['case']['id'] for e in ring],
                exits=[records[e]['answer']['parts'] for e in ring])


def check(a,h):
    rings=[]
    for r in circuits.group(a,h):
        b=r['seed']
        by={e:h[w.key(w.waves(a)[-1],b,t)] for e,t in enumerate(w.ROLES)}
        for ids in r['cycles']:
            if len(ids)==1:
                continue
            info=study(ids,by)
            step=tuple(r['chosen'][e] for e in ids)
            surface.require(step==ids[1:]+ids[:1] and len(set(step))==len(ids),'not a cycle')
            rings.append(dict(b=b,arm=r['arm'],by_first=ids in r['first_cycles'],**info))
    return rings


def summary(rows):
    def tally(k):
        group=[r for r in rows if r['arm']==k]
        failures=[r for r in group if r['aliases']]
        return dict(long=len(group),hit_one=sum(1 in r['ring'] for r in group),
              by_first=sum(r['by_first'] for r in group),
              conflicts=len(failures),same_sky_pairs=sum(len(r['aliases']) for r in group),
              across_previews=sum(any(z['hit'] for z in r['aliases']) for r in group))
    return {k:tally(k) for k in w.BRANCHES}


def report(n):
    rows=[r for a in range(1,n+1) for r in check(a,pages.replay(a))]
    combined=summary(rows)
    lines=['# 一条拼出的环需要什么记忆','',
         '[问题由来](../fieldnotes/441-who-closed-the-loop.md) · [程序](orbit.py) · '
         f'[逐项结果](orbit{n}.json) · [所有出口](loops{n}.md)','',
         '只检查长度至少为二的环，不重复计数不同起点。每个环的下一步都取自一个不同的人。'
         '检查的是单个环内部是否有两个输入给出逐字相同的首屏。若有，这个环要求在相同首屏后选到不同出口，'
         '不可能单靠固定的、无记忆且只看首屏的规则实现。反过来，没有冲突只表示这种查表规则存在。'
         '这不证明任何人学会了它，也不证明在不同环之间共用一套规则。','',
         '| 路 | 长环 | 经过 1 | 首项法保留 | 至少一对相同首屏 | 其中有人预演能区分两者的位置 |',
         '|---|---:|---:|---:|---:|---:|']
    for k,d in combined.items():
        lines.append('| '+' | '.join(map(str,[k]+[d[key] for key in
                     ('long','hit_one','by_first','conflicts','across_previews')]))+' |')
    lines+=['','## 相同首屏需要不同出口的所有环','',
            '每个条件都链接到实际做出这个选择的人。预演栏只计相同首屏的两位，'
            '还要检查其真正测量的位置是否给出不同产量。若能区分，也不能推断实际因此改变选择。','',
            '| 时钟 | 路 | 环 | 相同首屏 | 两边预演数 | 有区分力的位置被测过 | 一圈上限 |',
            '|---|---|---|---|---:|---|---|']
    nbad=0
    for row in rows:
        path='→'.join(sample_link(k,str(j)) for k,j in zip(row['ids'],row['ring'],strict=True))
        for q in row['aliases']:
            nbad+=1
            pair='、'.join(map(str,q['inputs']))
            lines.append(f"| {row['b']:02} | {row['arm']} | {path}→{row['ring'][0]} | {pair} | "
                         f"{q['previews']} | {'是' if q['hit'] else '否'} | 1/{row['inverse_upper_bound']} |")
    if not nbad:
        lines.append('| — | — | 没有上述冲突 | — | — | — | — |')
    lines+=['','附加假设是每次独立从只依赖同一首屏的同一分布采样，不使用入口编号、历史或任何预演。'
            '同一画面在一圈中出现 r 次就要得到 r 个不同的下一步，这些概率之和至多为 1，乘积至多为 (1/r) 的 r 次方。'
            '不同画面的上限相乘。此列是指定环、指定起点、这些额外假设下的上限，不是对来访者的估计。'
            '真实交接仍以有接收者的记录为准。']
    return {f'orbit{n}.md':'\n'.join(lines)+'\n',
            f'orbit{n}.json':surface.dump(dict(summary=combined,cycles=rows))+'\n'}
