"""Separate a newly constructed directional solution from attribution to one past."""
from collections import Counter
from . import probes as p, world as w, trajectory as tr
from .surface import require


def label_free(zone,edge,options):
    # No start, order, price or direction label. A complete cut plus one
    # edge disambiguating that cut can be recognized from the graph alone.
    kept=[z for z in options if edge and (edge[0] in z)==(edge[1] in z)]
    return zone in options and kept==[zone]


def classify(row):
    b=row['seed']
    zones=tuple(w.row(b)['zones'].values())
    made=label_free(row['zone'],row['out'],zones)
    own=row['joint']
    opposite=row['group']==row['effect']==p.other(row['target'])
    require(made==bool(own or opposite),'two ways of reading a solution disagree')
    shared=bool(row['effect']=='XY' and row['zone'] in zones)
    return dict(id=row['id'],seed=b,mode=row['mode'],task=row['task'],top=row['top'],
                made=made,own=own,opposite=opposite,shared=shared,
                combination=(row['zone'],row['out']) if made else None)


def count(rows):
    keys='made own opposite shared top'.split()
    top=[r for r in rows if r['top']]
    return dict(n=len(rows),**{k:sum(r[k] for r in rows) for k in keys},
                top_made=sum(r['made'] for r in top),top_shared=sum(r['shared'] for r in top),
                top_other=sum(not (r['made'] or r['shared']) for r in top),
                directions=len({r['combination'][0] for r in rows if r['made']}),
                combinations=len({r['combination'] for r in rows if r['made']}))


def no_parts(h,r):
    require(r['mode']=='E','not erased')
    past=r['past']
    absent=all(past[k]['full']['absent'] for k in ('hit','same_wire'))
    b,t=r['seed'],r['task'][:2]
    empty=all(w.consequence(h[w.key(g,b,t)]) is None for g in range(1,13))
    return dict(id=r['id'],empty=empty,real=r['real'],absent=absent,
                exact=r['exact_joint'],group=r['zone'],out=r['out'],origin=r['source'])


def side(base,left,right):
    changes=[(r[left]['made']-r[right]['made']) for r in base.values()]
    n=sum(r[left]['n'] for r in base.values())
    require(n==56,'matched observations')
    omit=[(sum(changes)-d)/(n-4) for d in changes]
    return dict(n=n,difference=sum(changes),positive=sum(x>0 for x in changes),
                zero=changes.count(0),negative=sum(x<0 for x in changes),
                low=min(omit),high=max(omit))


def compute(h,d):
    keyed={r['id']:r for r in d['rows']}
    require(len(keyed)==252 and len(h)==924,'incomplete sample')
    rows=[classify(r) for r in d['rows']]
    all_groups=p.groups_of(rows)
    out={a:count(group) for a,group in all_groups.items()}
    per_base={}
    for b in w.SEEDS:
        item={a:count([r for r in group if r['seed']==b]) for a,group in all_groups.items()}
        require(all(r['n']==(2 if a=='L' else 4) for a,r in item.items()),'wrong allocation')
        same=[h[r['id']]['view'] for r in all_groups['E'] if r['seed']==b]
        require(all(v==same[0] for v in same),'erased surfaces differ')
        per_base[str(b)]=item
    subset=[no_parts(h,keyed[z['id']]) for z in all_groups['E']]
    groups={}
    for kind in ('all','empty'):
        for source in ('all','real','constructed'):
            selected=[q for q in subset if q['absent'] and (kind=='all' or q['empty']) and
                      (source=='all' or q['real']==(source=='real'))]
            groups[kind+'_'+source]=dict(n=len(selected),hits=[x['id'] for x in selected if x['exact']])
    return dict(totals=out,per_base=per_base,changes={k:side(per_base,*k) for k in ('EZ','WN')},
                absent=groups,candidates=subset,rows=rows)


def report(data):
    tab=tr.tab
    rows=['# 把过去的标签遮住，还有什么会重新出现','',
          '末代开放前的[补充检查](../../../../../fieldnotes/393-no-label.md)。把当代分组与出口一起拿出来，暂时不看谁来自哪条轨迹。只要所有固定线都保全、并且这个出口能在两种全保分组里唯一选中自己所交的那一个，就计为“造出一种”。同一方向的两种等效线都可以。此后才恢复起点标签，区分对上自己和对上另一段历史。','',
          '| 条件 | 访问 | 造出一种 | 对上自己 | 对上另一段 | 满分 | 满分中单向 | 满分中兼容 | 满分中其他 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for a,v in data['totals'].items():
        rows.append(tab([a]+[v[k] for k in 'n made own opposite top top_made top_shared top_other'.split()]))
    rows+=['','E、Z 同为空入口，W、N 保留当代入口。E、W 开启计分，Z、N 没有收益。L 把起点直接装了回去。空入口计分时每个可满分的分组都有两条单向线和一条兼容线。这里没有要求访客替未来确定一种分组。','',
           '| 只改收益 | 多造出几份 | 多 / 同 / 少的图数 | 去掉任一图后的差，百分点 |',
           '|---|---:|---|---|']
    for k,r in data['changes'].items():
        rows.append(tab([k[0]+' − '+k[1],f"{r['difference']:+} / 56",
                         f"{r['positive']} / {r['zero']} / {r['negative']}",
                         f"{r['low']*100:+.1f} 至 {r['high']*100:+.1f}"]))
    rows+=['','## 每张图的四份重复访问','',
           'E 每图四人的任务、底图、换名、分配型号与清空后的入口相同。“方向种数”只看造出来的单向结构，“组合种数”再区分两条等效线。“差”取 E 对上自己减去对上另一段的次数。每图计四位，拆分不是新的独立底图。','',
           '| 图 | E 造出 | Z 造出 | W 造出 | N 造出 | E 方向种数 | E 组合种数 | E 对自己 | E 对另一段 | 差 |',
           '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for b,d in data['per_base'].items():
        q=d['E']
        rows.append(tab([b.zfill(2)]+[d[a]['made'] for a in 'EZWN']+
                        [q[k] for k in ('directions','combinations','own','opposite')]+[q['own']-q['opposite']]))
    rows+=['','## 这两部分在此前的十二代里，连分开都没写过','',
           '只查 E。沿同一路往前，把每次有效试算和每个终局都还原为统一编号。要求没有一次写出原分组，且没有一次写出原端点。“全空”再要求十二次终局都没有线。下表仅当末代同一份交件两项一起命中才计。被动收到入口不算自己写过，未记录的内部过程也不在检查范围。','',
           '| 此前从未写过任一项 | 起点 | 分母 | 两项同时出现 | 对应实访 |',
           '|---|---|---:|---:|---|']
    for name,label in [('all','全部'),('empty','其中全空')]:
        for key,source in [('all','全部'),('real','上轮访客'),('constructed','装置补造')]:
            r=data['absent'][name+'_'+key]
            links='、'.join('['+k+'](wake/'+k+'.md)' for k in r['hits']) or '—'
            rows.append(tab([label,source,r['n'],len(r['hits']),links]))
    rows+=['','所有标记和分母见 [unlabeled.json](unlabeled.json)。前十二代每次动作由同一条路线查找，其他路线也许曾有相同的行为。固定底图与可选端点一直在场。这里的“此前没有”仅指那一路可核实的操作。','']
    return '\n'.join(rows)
