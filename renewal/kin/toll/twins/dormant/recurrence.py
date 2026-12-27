"""After at least one blank, compare two concrete candidate endpoints on the same arrival."""
from collections import Counter
from . import world as w,trajectory as tr,metrics as m,channel
from .surface import require,dump


def events(h,through=12):
    out=[]
    for b in w.SEEDS:
        for t in w.COLD:
            start=w.start(b,t[1])
            prev=None
            for g in range(1,through+1):
                rec=h[w.key(g,b,t)]
                q=tr.observation(rec)
                if g>1 and not q['incoming'] and prev is not None and prev['out']!=start:
                    last=prev['out']
                    edge=q['out']
                    direction=w.effect(b,last)
                    code=('same' if direction==t[1] else
                          'opposite' if direction in ('X','Y') else 'ambiguous' if direction=='XY' else 'conflict')
                    require(prev['gen']<=g-2 and bool(last),'no genuine gap')
                    def tag(e):
                        return ('origin' if e==start else 'visitor' if e==last else
                                'other' if e else 'blank')
                    out.append(dict(id=q['id'],seed=b,arm=t[0],gen=g,foreign=last,original=start,
                           actual=edge,source=prev['id'],blank_count=g-prev['gen']-1,
                           label=code,case=tag(edge),first=tag(q['first']),
                           chose_first=q['first_wire'],old_rank=channel.rank(b,g,start),
                           new_rank=channel.rank(b,g,last),was_first=prev['first_wire']))
                if q['out']:
                    prev=q
    return out


def summary(rows):
    c=Counter(r['case'] for r in rows)
    first=Counter(r['first'] for r in rows if r['actual'])
    take=[r for r in rows if r['case'] in ('origin','visitor')]
    return dict(n=len(rows),seeds=len({r['seed'] for r in rows}),trails=len({r['id'][3:] for r in rows}),
                origin=c['origin'],visitor=c['visitor'],other=c['other'],blank=c['blank'],
                predicted_old=first['origin'],predicted_recent=first['visitor'],
                old_nonfirst=sum(r['case']=='origin' and not r['chose_first'] for r in take),
                recent_nonfirst=sum(r['case']=='visitor' and not r['chose_first'] for r in take),
                both_first=sum(r['case']=='visitor' and r['chose_first'] and r['was_first'] for r in take))


def compute(h,through=12):
    rows=events(h,through)
    first={}
    for r in rows:
        first.setdefault(r['id'][3:],r)
    return dict(through=through,all=summary(rows),first_per_path=summary(list(first.values())),
                categories={a+'_'+label:summary([r for r in rows if r['arm']==a and
                              (label=='all' or r['label']==label)])
                            for a in 'FP' for label in ('all','same','opposite','ambiguous','conflict')},
                rows=rows)


def report(d):
    out=['# 中途改出来的线与原线，哪根更容易从空白重现','',
         '看见[第 16 图的反向线回来](../../../../../fieldnotes/377-the-other-return.md)后增加的描述性比较。只比较前十二代。每次新访客面对空入口，往前找最近一次非空的访客出口。它必须和这一支最初的端点不同，而且中间至少有一次确实的空置。新访客看不到两根候选线。两根线都在当下六种可选线中，机会分母完全相同。','',
         '同方向指另一条等效线。反方向指唯一支持另一种分组。兼容或冲突表示不能单独指定某一分组。每一行分别比较此次写出的实际端点与两个候选。相同轨迹可能贡献多次机会，另按每条轨迹第一次有这种机会核对。','',
         '| 条件 | 可比机会 | 涉及底图 | 原线 | 中途线 | 另选 | 空 | 原线且非首对 | 中途线且非首对 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    def line(label,v):
        return tr.tab([label]+[v[k] for k in ('n','seeds','origin','visitor','other','blank','old_nonfirst','recent_nonfirst')])
    out.append(line('全部',d['all']))
    out.append(line('各路首次',d['first_per_path']))
    for a in 'FP':
        for label,name in [('all','全部'),('same','同方向'),('opposite','反方向'),
                           ('ambiguous','兼容'),('conflict','冲突')]:
            out.append(line(a+' '+name,d['categories'][a+'_'+label]))
    x=d['all']
    out+=['',f"保留实访哪些位置选择接线不变，仅把这些非空动作改成取排在最前的两个可用端点。这条对照会命中原线 {x['predicted_old']} 次、中途线 {x['predicted_recent']} 次。实际重新接中中途线的情形中，{x['both_first']} 次前后两位都恰好取各自的首对。这个程序用于检查顺序捷径，不能代替访客。",'',
          '“最近一次”本身可能受先前编号、收费和谁曾接线影响。每次空置都会改变后续能否进入比较。多次出现不证明某种方向有内在生存优势。上一位选的线也不因为与起点不同就算在它当时答错。所有可比机会随 [recurrence.json](recurrence.json) 保留。','',
          '## 两个候选之一确实回来','',
          '| 再现位置 | 中途来源 | 空几代 | 原端点 | 中途端点 | 本次出口 | 命中谁 | 首对 |',
          '|---|---|---:|---|---|---|---|---|']
    def link(k):
        return f"[{k}]({w.NAMES[w.stage(int(k[:2]))]}/{k}.md)"
    for r in d['rows']:
        if r['case'] in ('origin','visitor'):
            out.append(tr.tab([link(r['id']),link(r['source']),r['blank_count'],r['original'],r['foreign'],
                               r['actual'],'原线' if r['case']=='origin' else '中途线','是' if r['chose_first'] else '否']))
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    print(report(compute(tr.collect(12))),end='')
