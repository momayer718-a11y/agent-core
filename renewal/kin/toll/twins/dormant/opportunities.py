"""Post hoc sensitivity to the entry, echoing it, and the host's double credit."""
from collections import Counter
from functools import lru_cache
from . import world as w, verify, surface, check, trajectory as tr, metrics as m
from .surface import require


@lru_cache(None)
def grid(b,edge):
    panel=w.panel(b,13,'FXW',edge)
    results={}
    for expr in verify.actions(panel):
        q=surface.evaluate(panel,expr)
        require(dict(q,expr=expr)==check.independent(expr,panel),'conflicting scores')
        key=w.answers({'seed':b,'gen':13},q)
        zone,out=key
        require(key not in results,'duplicated option')
        penalty=int(bool(edge and edge==out and q['parts'][2]))
        require(penalty==int(bool(edge and edge==out and (edge[0] in zone)==(edge[1] in zone))),
                'wrong co-location')
        results[key]=(q['score'],q['score']-penalty)
    require(len(results)==882,'incomplete grid')
    return results


def optimum(scores,rule):
    high=max(v[rule] for v in scores.values())
    return high,sorted(k for k,v in scores.items() if v[rule]==high)


def potential(b,entry):
    blank=grid(b,None)
    full=grid(b,entry)
    require(blank.keys()==full.keys(),'different option set')
    levels=[]
    for name,data,j in [('empty',blank,0),('keep',full,0),('once',full,1)]:
        best,win=optimum(data,j)
        levels.append((name,dict(best=best,n=len(win),pairs=win,
                            zones=sorted({z for z,e in win}),copies=sum(e==entry for z,e in win))))
    p=dict(levels)
    common=set(map(tuple,p['empty']['pairs']))&set(map(tuple,p['keep']['pairs']))
    return dict(entry=entry,effect=w.effect(b,entry),**p,overlap=len(common),
                gained=p['keep']['n']-len(common),lost=p['empty']['n']-len(common))


def evaluate(q,p):
    b=q['seed']
    e=p['entry']
    pair=q['zone'],q['out']
    out={'id':q['id'],'zone':pair[0],'wire':pair[1],'score':q['score'],'optimum':{}}
    for key,entry,idx in [('keep',e,0),('empty',None,0),('once',e,1)]:
        score=grid(b,entry).get(pair,(0,0))[idx]
        out[key]=score
        out['optimum'][key]=p[key]['best']==score
    require((q['mode']=='W' and q['incoming']==e and out['keep']==q['score']) or
            (q['mode']=='E' and q['incoming'] is None and out['empty']==q['score']),'incorrect rescore')
    out['copy']=q['out']==e
    out['promoted']=out['optimum']['keep'] and not out['optimum']['empty']
    out['sensitive']=out['optimum']['keep'] and not out['optimum']['once']
    out['zone_survives']=pair[0] in p['once']['zones']
    return out


def analyze(h,d):
    records={x['id']:x for x in d['rows']}
    rows=[]
    for b in w.SEEDS:
        for t in w.COLD:
            cold_key=w.key(12,b,t)
            prior=m.observation(h[cold_key])
            e=prior['out']
            if not e:
                continue
            probe={a:records[w.key(13,b,t+a)] for a in 'WENZ'}
            x=potential(b,e)
            value={k:evaluate(probe[k],x) for k in 'WE'}
            rows.append(dict(seed=b,task=t,previous=cold_key,from_blank=prior['new'],
                             old=prior['start'],potential=x,**value,
                             no_points={k:dict(id=probe[k]['id'],wire=probe[k]['out'],zone=probe[k]['zone'])
                                        for k in 'NZ'}))
    require(len(rows)==d['contrasts']['WE_different']['joint']['n'],'missing treatment')
    totals=Counter()
    for r in rows:
        a=r['W']
        totals.update(n=1,top=a['optimum']['keep'],copied=a['copy'],new_optimum=a['promoted'],
                      copy_promoted=a['copy'] and a['promoted'],copy_sensitive=a['copy'] and a['sensitive'],
                      control_copy=r['E']['copy'],control_new=r['E']['promoted'],
                      zero_keep=r['no_points']['N']['wire']==r['potential']['entry'],
                      zero_empty=r['no_points']['Z']['wire']==r['potential']['entry'])
    return dict(totals=dict(totals),rows=rows)


def report(d):
    def label(k):
        return k[3:5]+' '+k[6:]
    def probe(r):
        return f"[{r['zone'] or '弃'} / {r['wire'] or '空'}](wake/{r['id']}.md)"
    def win(p):
        return f"{p['best']} / {len(p['zones'])} / {p['n']} / {p['copies']}"
    lines=['# 把同一份动作放回三种计分条件','',
           '这是看到[第 2 图的第三种分组](../../../../../fieldnotes/402-an-extra-answer.md)后做的计算。覆盖第十二代所有非空出口。W 和 E 是不同人的真实作答。表中的改分只复算已有动作，不能当成换规则后的人会怎么选。','',
           '每个条件都枚举全部 882 个归一方案。空入口是 E 的规则。保留是 W 的规则。第三列计算只改一处，若同时写回入口的同一对端点，且两端同区，这两项合计只加一分。其余项目和候选不变，即使不同颜色的固定线重合也保留原来的分。','',
           '## 最高分方案的集合','',
           '每格依次是最高分、能得最高分的分组数、能得最高分的方案数、其中出口等于这根来线的方案数。新增和退出比较保留与空入口的最优方案集合。字母和编号归一后再比较。','',
           '| 图与起点 | 来线 | 指向 | 空入口 | 保留 | 重复只加一次 | 新增 | 退出 |',
           '|---|---|---|---|---|---|---:|---:|']
    for row in d['rows']:
        k=row['previous']
        p=row['potential']
        lines.append(tr.tab([f'[{label(k)}](late/{k}.md)',p['entry'],p['effect']]+
                     [win(p[t]) for t in ('empty','keep','once')]+[p['gained'],p['lost']]))
    lines+=['','## 同一条轨迹的两位来访者，分别交了什么','',
            '分组和端点的链接指向实际访问，紧跟的三列对同一份动作重新计算。星号表示在那种计分下能拿该条件的最高分。','',
            '| 来路 | 处理 | 分组 / 出口 | 保留 | 清空 | 重复只加一次 |',
            '|---|---|---|---:|---:|---:|']
    for row in d['rows']:
        for a in 'WE':
            r=row[a]
            lines.append(tr.tab([label(row['previous']),a,probe(r)]+
                         [str(r[t])+(' ★' if r['optimum'][t] else '') for t in ('keep','empty','once')]))
    lines+=['','## 同样的入口，没有收益时','',
            '| 来路 | 之前的线 | N 有来线 | Z 空入口 |',
            '|---|---|---|---|']
    for r in d['rows']:
        lines.append(tr.tab([label(r['previous']),r['potential']['entry']]+[probe(r['no_points'][a]) for a in 'NZ']))
    lines+=['','[完整最优集合与来源](opportunities.json)。计分条件能改变哪些动作可以最优。真实观察还要检查访客选了哪个，是否有别的最优选择。末代没有再派人读这些出口，不能据此估计它们还能留几代。','']
    return '\n'.join(lines)
