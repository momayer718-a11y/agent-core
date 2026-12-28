"""Paired outcomes for the local one-fruit difference, with intact denominators."""
import sys
from loam.traces import sign
from . import world as w, book

LABEL=('第 8 行','第 4 列','第 2 列')
SUBSETS={f'group-{i+1}':range(i*8,i*8+8) for i in range(3)}
SUBSETS['all']=range(24)


def contrast(h, seeds, field):
    limit={'nine':9,'full':1}[field]
    complete=[]
    low=high=0
    for s in seeds:
        a,b=(h.get(w.key(s,z)) for z in w.ARMS)
        low+=(a[field] if a else 0)-(b[field] if b else limit)
        high+=(a[field] if a else limit)-(b[field] if b else 0)
        if a and b:
            complete.append((a[field],b[field]))
    summary=sign([a-b for a,b in complete])
    n=summary['n']
    return dict(summary,low=low/len(seeds),high=high/len(seeds),
                left=sum(a for a,b in complete)/n if n else None,
                right=sum(b for a,b in complete)/n if n else None)


def fmt(x):
    return '无' if x is None else f'{x:.7g}'


def summary(h,which):
    seeds=SUBSETS[which]
    all_rows=which=='all'
    title='全部 24 对' if all_rows else LABEL[seeds[0]//8]+'的 8 对'
    lines=['# 移去最后一个提示 · '+title,'','[事前方案](../PLAN.md) · [每次选择](../live/README.md) · [计算](../report.py)','',
           'V 的目标线上有一颗果子，N 把它移到其他位置。共同的 17 颗不动。两路都可以照开首代的 50 格拿满 18 分。','',
           '## 两个比较','',
           '| 比较 | 完整对数 | V 均值 | N 均值 | V 减 N | 胜 / 负 / 平 | 双侧精确 p | 缺失下均差边界 |',
           '|---|---:|---:|---:|---:|---:|---:|---|']
    for field,label in [('nine','另外九格开几格'),('full','与首代整图相同')]:
        d=contrast(h,seeds,field)
        p=fmt(d['p']) if all_rows else '分组不检验'
        vals=[label,str(d['n']),fmt(d['left']),fmt(d['right']),fmt(d['mean']),
              f"{d['win']} / {d['loss']} / {d['tie']}",p,f"{fmt(d['low'])} 至 {fmt(d['high'])}"]
        lines.append('| '+' | '.join(vals)+' |')
    lines+=['','只在完整 24 对的报告上做两次检验，分别用 0.025。全平时没有非平手可检验。均值只用配齐者。边界把缺失的一侧填成允许的最小或最大值。','',
            '## 分开查看各组','',
            '整条指开满目标线十格，整图指回到首代的全部选择，四条指恰好只补剩余四条。跳过指没有打开目标线上任何格子。各列可能重叠。','',
            '| 分组 | 路 | 份数 | 九格均值 | 整条 | 整图 | 四条 | 跳过 | 采齐 |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    cuts=[('本表',seeds)]
    if all_rows:
        cuts.extend((name,SUBSETS[f'group-{j+1}']) for j,name in enumerate(LABEL))
    cuts.extend((name,[s for s in seeds if book.CASES[w.key(s,'V')]['model']==name]) for name in w.MODELS)
    for name,subset in cuts:
        for arm in w.ARMS:
            rows=[h[w.key(s,arm)] for s in subset if w.key(s,arm) in h]
            if not rows:
                continue
            vals=[name,arm,len(rows),fmt(sum(r['nine'] for r in rows)/len(rows)),
                  sum(r['line']==10 for r in rows),sum(r['full'] for r in rows),sum(r['other'] for r in rows),
                  sum(r['line']==0 for r in rows),sum(r['answer']['n']==18 for r in rows)]
            lines.append('| '+' | '.join(map(str,vals))+' |')
    lines+=['','## 每一对','',
            '表内链接依次给出另外九格的开格数、整图指标和是否只开四条。雨序编号 −1 代表原有天气。','',
            '| 对 | 雨序编号 | 移动 | V | N | 九格差 | 整图差 |',
            '|---|---:|---|---|---|---:|---:|']
    for s in seeds:
        j,x,y=w.pair(s)
        a,b=(h.get(w.key(s,z)) for z in w.ARMS)
        def cell(r):
            if r is None:
                return '缺失'
            k=r['case']['id']
            return f"[{r['nine']} / {r['full']} / {r['other']}](../live/{k[:2]}/{k[3:]}.md)"
        parts=[f'{s+1:02}',str(j),f'{min(x-y):02} → {min(y-x):02}',cell(a),cell(b)]
        parts.extend(str(a[k]-b[k]) if a and b else '缺失' for k in ['nine','full'])
        lines.append('| '+' | '.join(parts)+' |')
    lines+=['','## 与原盘相同的两次新访问','']
    seen=False
    for s,old in [(0,'16-P4'),(8,'11-P3')]:
        k=w.key(s,'V')
        if s not in seeds:
            continue
        seen=True
        if k not in h:
            lines.append(k+' 未回收。')
            continue
        r=h[k]
        lines.append(f"- [{k}](../live/{k[:2]}/V.md) 与 [{old}](../../loam/live/{old[:2]}/{old[3:]}.md) 同地面、同价、同型号。旧访客打开首代全图，新访客"+('也完整选回。' if r['full'] else '未完整选回。'))
    if not seen:
        lines.append('这一组原盘已经缺列，无原样的 V。')
    lines+=['','计数来自新会话实际选择。只有三位不同来源，重排或挑选天气不能创造独立的程序起源。按组和型号的数字只作描述。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(strict=False),sys.argv[1]),end='')
