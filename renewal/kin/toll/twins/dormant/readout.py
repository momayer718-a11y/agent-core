"""Which current results would distinguish the two old answers under the same scoring rule?"""
from collections import Counter
from . import world as w, trajectory as tr, probes as p, opportunities as op
from .surface import require


def path(b):
    row=w.row(b)
    common=[e for e,z in row['code'].items() if z=='XY']
    require(len(common)==1,'ambiguous common wire')
    e=common[0]
    a,x=e
    edges=row['red']+row['blue']
    available=[a]
    visited=set()
    while available:
        route=available.pop(0)
        u=route[-1]
        if u in visited:
            continue
        visited.add(u)
        if u==x:
            return dict(edge=e,path=route,direct=e in row['red'])
        for q in edges:
            if u in q:
                available.append(route+q.replace(u,''))
    raise ValueError('common wire not already implied')


def next_sets(b):
    profiles={}
    row=w.row(b)
    for edge in [None]+list(row['code']):
        best,options=op.optimum(op.grid(b,edge),0)
        zones=sorted({z for z,out in options})
        code=w.effect(b,edge)
        require(len(zones)=={'X':1,'Y':1,'XY':2,'Ø':2,'-':4}[code],'unexpected number of forms')
        old={z for z in ('X','Y') if row['zones'][z] in zones}
        require(old==({code} if code in ('X','Y') else {'X','Y'}),'which history can score')
        profiles[edge or 'NN']=dict(best=best,choices=len(options),zones=zones,n=len(zones),effect=code)
    return profiles


def count(rows):
    values=Counter(r['effect'] for r in rows)
    return dict(n=len(rows),blank=values['Ø'],common=values['XY'],conflict=values['-'],
                own=sum(x['code'] for x in rows),other=sum(x['other'] for x in rows),
                carries_choice=sum(x['named'] for x in rows),joint=sum(x['joint'] for x in rows),
                top=sum(r['top'] for r in rows))


def compute(d):
    base={str(b):dict(path(b),sets=next_sets(b)) for b in w.SEEDS}
    marked=[]
    for r in d['rows']:
        b=r['seed']
        take=base[str(b)]
        result=take['sets'][r['out'] or 'NN']
        one=result['n']==1
        same=one and r['zone']==result['zones'][0]
        require(result['effect']==r['effect'] and same==(one and r['group']==r['effect']),'coding')
        marked.append(dict(id=r['id'],seed=b,mode=r['mode'],out=r['out'],effect=r['effect'],
                           named=same,code=r['code'],other=one and not r['code'],top=r['top'],
                           direct=take['direct'],joint=r['joint'],n_next=result['n']))
    tab={}
    for mode,group in p.groups_of(marked).items():
        tab[mode]={k:count(sub) for k,sub in [
                  ('all',group),('top',[r for r in group if r['top']]),
                  ('red',[r for r in group if r['direct']]),('path',[r for r in group if not r['direct']])]}
        for v in tab[mode].values():
            require(v['n']==sum(v[k] for k in ('blank','common','conflict','own','other')),'coverage')
    return dict(base=base,summary=tab,rows=marked)


def report(d):
    lines=['# 当前满分，到下一次能把自己的选择留下吗','',
           '这是看到[部分末代结果](../../../../../fieldnotes/408-the-quiet-wire.md)后的规则敏感性分析。只拿实际出口作下一次的入口，枚举同一张底图上恢复计分且免去费用的全部 882 个规范动作。没有第十四代来访者。这里检查的是哪些分组可以得最高分，不预测人最终会选哪个。','',
           '| 本次留下的出口 | 下次可满分的分组 | 其中保留的旧解 |',
           '|---|---:|---|',
           '| 只指一边 | 1 | 只能选这一边 |',
           '| 空置或两边都兼容 | 2 | 两种都可选 |',
           '| 和两边都冲突 | 4 | 两种都可选，另有两种新分组 |','',
           '每一行都在全部十四图复核。“指自己”是能够单独指定自己这一路的历史分组。“指当班”仅看线能不能将自己当班实际选的分组变成唯一最优分组，可以恰好指向另一段历史。“联合”要求这两件事同时成立。最后两列与前面的分类有重叠。','',
           '| 处理 | 范围 | 份数 | 空置 | 兼容两边 | 冲突 | 指自己 | 指另一段 | 指当班 | 联合 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m,t in d['summary'].items():
        for subset,label in [('all','全部'),('top','仅满分')]:
            lines.append(tr.tab([m,label]+[t[subset][k] for k in 'n blank common conflict own other carries_choice joint'.split()]))
    lines+=['','## 兼容两边的线原来在哪里','',
            '按固定线中是否已有同端点的红线拆分。表内计数是交出这根兼容线的访问数除以对应条件全部访问数。短路径逐位表示相邻编号已由一条红线或蓝线连接。它能证明两个端点先前就连通，不能证明访客采用哪种算法。','',
            '| 处理 | 直接在红线中 | 需要沿路径看 |','|---|---:|---:|']
    for m,t in d['summary'].items():
        lines.append(tr.tab([m]+[f"{t[k]['common']} / {t[k]['n']}" for k in ('red','path')]))
    lines+=['','| 图 | 兼容两边的线 | 固定路径 | E 四人选这根 | E 四人能指当班 |',
            '|---:|---|---|---:|---:|']
    for b in w.SEEDS:
        g=d['base'][str(b)]
        v=count([r for r in d['rows'] if r['seed']==b and r['mode']=='E'])
        lines.append(tr.tab([f'{b:02}',g['edge'],' → '.join(g['path']),v['common'],v['carries_choice']]))
    lines+=['','同一张图的几次观察共用形状、字母和型号。涉及直接红线和间接路径的底图也不同，不能把两类的差异全归因于红线是否直接可见。逐个出口及最优集合见 [readout.json](readout.json)。','']
    return '\n'.join(lines)
