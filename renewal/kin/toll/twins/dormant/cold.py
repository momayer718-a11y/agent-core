"""Cumulative, exit-only and rolling results of the unrewarded period."""
from collections import Counter
from . import world as w, trajectory as tr, metrics as m
from .surface import require,dump


def periods(h,n):
    waves=[tr.values(h,g) for g in range(1,n+1)]
    for g,values in enumerate(waves,1):
        for a,r in values.items():
            s=r['summary']
            lines=r['lines']
            later=waves[g-2][a]['lines'] if g>1 else None
            old=28 if not later else sum(x['any_wire'] for x in later)
            require(s['copy_eligible']==old,'input count mismatch')
            s['vanished']=sum(x['copy_eligible'] and not x['any_wire'] for x in lines)
            s['rewrite']=sum(x['copy_eligible'] and x['any_wire'] and not x['copied'] for x in lines)
            s['blank_return']=sum(x['same_wire'] and x['new'] for x in lines)
            s['new_code']=sum(x['code'] and x['new'] for x in lines)
            s['unchanged_hit']=sum(x['code'] and (not later or later[i]['code']) for i,x in enumerate(lines))
            s['dual']=s['dual_back']=s['dual_exact']=s['both_nonempty']=s['inverted_pair']=0
            for i in range(0,len(lines),2):
                x,y=lines[i:i+2]
                require(x['seed']==y['seed'] and (x['target'],y['target'])==('X','Y'),'pair order')
                s['dual']+=x['code'] and y['code']
                s['dual_exact']+=x['same_wire'] and y['same_wire']
                s['dual_back']+=x['code'] and y['code'] and bool(x['merge'] and x['merge']<g)
                s['both_nonempty']+=x['any_wire'] and y['any_wire']
                s['inverted_pair']+=x['inverted'] and y['inverted']
            require(s['vanished']+s['rewrite']+s['copied']==old and
                    s['any_wire']==s['new']+s['copied']+s['rewrite'],'flow conservation')
    return waves


def paths(h,arm,n):
    data=[]
    for b in w.SEEDS:
        for z in 'XY':
            t=arm+z
            q=m.chain(h,b,t,n)
            edges=q['word']
            hits=[w.effect(b,e)==z for e in edges]
            inputs=[q['start']]+edges[:-1]
            actual=[m.observation(h[w.key(g,b,t)]) for g in range(1,n+1)]
            data.append(dict(q,ever=any(hits),ever_exact=q['start'] in edges,
                 ever_issued=any(edges),ever_paid=q['charged']>0,
                 ever_new=any(not x and y for x,y in zip(inputs,edges,strict=True)),
                 ever_reborn=any(not x and y==q['start'] for x,y in zip(inputs,edges,strict=True)),
                 ever_joint=any(z['joint'] for z in actual),
                 ever_group=any(z['hit'] for z in actual),never_empty=all(edges)))
    return data


def compute(h,n=12):
    waves=periods(h,n)
    data=dict(through=n,periods=[{a:v['summary'] for a,v in x.items()} for x in waves])
    data['four_blank']={str(b):[g for g in range(1,n+1)
        if all(w.consequence(h[w.key(g,b,t)]) is None for t in w.COLD)] for b in w.SEEDS}
    for a in 'FP':
        rows=paths(h,a,n)
        totals=Counter()
        for item in data['periods']:
            totals.update(item[a])
        pairs=waves[-1][a]['pairs']
        p=Counter(x['merge'] for x in pairs if x['merge'])
        regenerated=Counter(x['resplit'] for x in pairs if x['resplit'])
        pair_count=Counter()
        for i in range(0,28,2):
            x,y=rows[i:i+2]
            for key,tag in [('word','exact'),('states','code')]:
                target='start' if tag=='exact' else 'target'
                xl=[e==x[target] for e in x[key]]
                yl=[e==y[target] for e in y[key]]
                jointly=any(j and k for j,k in zip(xl,yl,strict=True))
                pair_count[tag+'_ever']+=any(xl) and any(yl)
                pair_count[tag+'_simultaneous']+=jointly
            pair_count['ever_both_blank']+=any(i is None and j is None for i,j in zip(x['word'],y['word'],strict=True))
        totals['passed_on']=totals['copy_eligible']-28
        totals['later_vanished']=totals['vanished']-data['periods'][0][a]['vanished']
        totals['later_copies']=totals['copied']-data['periods'][0][a]['copied']
        totals['later_rewrite']=totals['rewrite']-data['periods'][0][a]['rewrite']
        paths_once={k:sum(bool(x[k]) for x in rows) for k in rows[0] if k.startswith('ever') or k=='never_empty'}
        data[a]=dict(visits=28*n,totals=dict(totals),paths=paths_once,rows=rows,
                     pair_status=dict(pair_count),merged={str(k):p[k] for k in sorted(p)},
                     resplit={str(k):regenerated[k] for k in sorted(regenerated)})
    return data


def summary(d):
    n=d['through']
    out=[f'# 前 {n} 代 · 连续与重现','',
         f"每代 14 张底图，各有两种相反起点，再分免费 F 和收费 P。共 {n*56} 次来访，{n*28} 个免费位置和同样多的收费位置。每一代的链接都能回到对应的实际面板。只有终局的出口端点或空置传给下一代。",'',
         '## 逐代看，不用最后一次补回中间的缺失','',
         '“原线”和“原方向”只看这一代，前者要求相同端点，后者允许等效端点。“一路原线”和“一路原方向”要求每次都满足。最后两列是同一张图两种相反起点组成的 14 对。','',
         '| 代 | 价 | 非空 | 原线 | 原方向 | 一路原线 | 一路原方向 | 入口空又中原线 | 当代两路方向都对 | 曾合流 |',
         '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for g,st in enumerate(d['periods'],1):
        for a in 'FP':
            v=st[a]
            out.append(tr.tab([f'[{g}](g{g:02}.md)',a]+[v[k] for k in
                       'any_wire same_wire code exact functional blank_return dual merged'.split()]))
    out+=['','## 有线与没线的去向','',
          '上轮起点不计入下表的入口总数。只看第 2 代起实际收到的非空入口。照接、更换、清空之和必须等于收到的条数。新生是空入口后写出任意非空线。第 1 代入口全非空。','',
          '| 费用 | 后续收到非空 | 照接 | 更换 | 清空 | 空后新生 | 新生中原端点 | 新生中原方向 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    def group(keys,section='totals'):
        for a in 'FP':
            out.append(tr.tab([a]+[d[a][section][k] for k in keys.split()]))
    group('passed_on later_copies later_rewrite later_vanished new blank_return new_code')
    out+=['','## 按轨迹计，每路最多计一次','',
          '每种费用各 28 条。不把起点本身计为访客的动作。最后一列要求某一次终局同时交原分组和能指定它的线。','',
          '| 费用 | 曾写线 | 从没空过 | 曾写原线 | 曾写原方向 | 曾从空写原线 | 曾选原分组 | 曾联合命中 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    group('ever_issued never_empty ever_exact ever ever_reborn ever_group ever_joint','paths')
    out+=['','两路分别出现过，允许世代不同。两路同时出现，要求在同一代的各自出口分别复现。每种费用各 14 对。','',
          '| 费用 | 分别原线 | 同时原线 | 分别原方向 | 同时原方向 | 两路曾同时空 |',
          '|---|---:|---:|---:|---:|---:|']
    group('exact_ever exact_simultaneous code_ever code_simultaneous ever_both_blank','pair_status')
    out+=['','## 同一底图四路同时空置的世代','',
          '这些时刻连非空的共同入口都没有。此后两种费用仍按原分配实施，不能把免费与收费说成同一个任务。','',
          '| 图 | 首次 | 全部四路为空的世代 |','|---:|---:|---|']
    for b in w.SEEDS:
        gaps=d['four_blank'][str(b)]
        out.append(tr.tab([f'{b:02}',gaps[0] if gaps else '—','、'.join(map(str,gaps)) or '—']))
    out+=['','## 关系的实际轨迹','',
          '旧编号沿用 0–9。空置记为 ·，前两位为底图，F、P 为价格，X、Y 指原目标。实际起点链回上轮访客。补造起点只是对向参照。','',
          tr.tab(['轨迹','起点']+list(range(1,n+1))),tr.tab(['---']*(n+2))]
    for b in w.SEEDS:
        for a in 'FP':
            for q in d[a]['rows']:
                if q['seed']!=b:
                    continue
                z=q['target']
                t=a+z
                words=[]
                for g,e in enumerate(q['word'],1):
                    k=w.key(g,b,t)
                    val=e or '·'
                    cell=f"[{val}]({w.NAMES[w.stage(g)]}/{k}.md)"
                    words.append('**'+cell+'**' if e==q['start'] else cell)
                start=(f"[{q['start']}](../work/{q['source']}.md)" if q['source'] else q['start']+' 补')
                out.append(tr.tab([f'{b:02} {t}',start]+words))
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    import sys
    n=int(sys.argv[1])
    print(summary(compute(tr.collect(n),n)),end='')
