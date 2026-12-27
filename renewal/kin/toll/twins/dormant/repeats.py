"""Screen every physical candidate, including those never written, for repeated reassembly."""
from collections import Counter
from . import world as w,trajectory as tr,channel
from .surface import dump,require


def catalog(h,n):
    out=[]
    for b in w.SEEDS:
        for t in w.COLD:
            start=w.start(b,t[1])
            values=[tr.observation(h[w.key(g,b,t)]) for g in range(1,n+1)]
            for edge,code in w.row(b)['code'].items():
                kind=('origin' if edge==start else 'equivalent' if code==t[1] else
                      'opposite' if code in ('X','Y') else 'both' if code=='XY' else 'conflict')
                found=[q for q in values if q['out']==edge]
                counter=Counter()
                for visit in found:
                    counter['new' if not visit['incoming'] else
                            'copy' if visit['incoming']==edge else 'change']+=1
                times=[q['gen'] for q in found]
                seen=([0] if edge==start else [])+times
                returns=[j for i,j in zip(seen,seen[1:]) if j>i+1
                         and any(not q['out'] for q in values[i:j-1])]
                out.append(dict(seed=b,path=t,origin=start,line=edge,kind=kind,times=times,
                     count=len(times),returns=returns,after_blank=len(returns),
                     new=counter['new'],copy=counter['copy'],recode=counter['change'],
                     used_first=sum(q['first_wire'] for q in found),
                     models=len({q['model'] for q in found}),
                     ranks=[channel.rank(b,j,edge) for j in times],
                     visits=[q['id'] for q in found]))
    require(len(out)==336 and sum(x['count'] for x in out)==sum(
        w.consequence(h[w.key(g,b,t)]) is not None for g in range(1,n+1) for b,t in w.order(g)),
        'unmatched events')
    return out


def score(rows):
    return dict(n=len(rows),once=sum(x['count']>=1 for x in rows),
                twice=sum(x['count']>=2 for x in rows),four=sum(x['count']>=4 for x in rows),
                returns=sum(x['after_blank'] for x in rows),
                gap_twice=sum(x['after_blank']>=2 for x in rows),
                high=max((x['count'] for x in rows),default=0))


def compute(h,n):
    data=catalog(h,n)
    grouped={a:{kind:score([q for q in data if q['path'][0]==a and q['kind']==kind])
               for kind in ('origin','equivalent','opposite','both','conflict')} for a in 'FP'}
    return dict(through=n,grouped=grouped,rows=data)


def report(d):
    out=[f"# 前 {d['through']} 代 · 同一条线反复出现",'',
         '第 16 图免费 X 的 78 在第 8 代第四次出现后，追加这一项全量检查。56 条轨迹各有 6 条可能出口，共 336 种“轨迹与端点”组合。每条都查，包含一次都没出现过的候选。计数只含访客的终局，不计起点。','',
         '“隔空回来”要求同一根线的两次出现之间至少有一次真实空置。两次之间允许有其他线。起点仅作为原线的第一次参照，这使原线有额外的历史机会。另一份 [只跟最近一次不同来线的比较](recurrence.py) 使用更窄的条件。这里不能用出现次数直接比较五类线的生存能力。','',
         '| 费用 | 相对起点 | 候选数 | 至少一次 | 至少两次 | 至少四次 | 单条最多出现 | 隔空回来总次数 | 至少两次隔空回来 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    labels={'origin':'原端点','equivalent':'等效','opposite':'反向','both':'兼容两者','conflict':'冲突'}
    for a,groups in d['grouped'].items():
        for k,v in groups.items():
            out.append(tr.tab([a,labels[k]]+[v[x] for x in 'n once twice four high returns gap_twice'.split()]))
    out+=['','## 所有实际出现至少两次的组合','',
          '位置按当代四个可用字母的六个升序端点对排序，1 表示最前一对。新写只统计从空入口开始的情形。改写时入口有别的线，照接时入口已经有这条线。','',
          '| 轨迹 | 端点 | 类型 | 出现世代 | 当时位置 | 新写 | 改写 | 照接 | 隔空重现世代 | 不同型号 |',
          '|---|---|---|---|---|---:|---:|---:|---|---:|']
    for r in sorted(d['rows'],key=lambda row:-row['count']):
        if r['count']<2:
            continue
        links=[f"[{j}]({w.NAMES[w.stage(j)]}/{k}.md)" for j,k in zip(r['times'],r['visits'],strict=True)]
        out.append(tr.tab([f"{r['seed']:02} {r['path']}",r['line'],labels[r['kind']],
                    '、'.join(links),'、'.join(map(str,r['ranks'])),r['new'],r['recode'],r['copy'],
                    '、'.join(map(str,r['returns'])) or '—',r['models']]))
    out+=['','相同的输出能被不同的选择方式造出来。第 8 代才开始全量追查，已见例子是诊断线索，不能当成事先挑定的成功个案。','']
    return '\n'.join(out)


if __name__=='__main__':
    import sys
    n=int(sys.argv[1])
    print(report(compute(tr.collect(n),n)),end='')
