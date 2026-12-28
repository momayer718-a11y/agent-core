"""Paired outcomes for complete relay cohorts. No observation goes back into a visit."""
import sys
from loam.report import decimals,exact_p,mean
from loam.surface import require,show
from canopy.report import line,title,exact,available
from . import book,world as w


def detect_gap(h,s,arm):
    require(arm in ('A','T'),'no genuine predecessor label for erased inputs')
    first,second=[h[w.key(s,arm,g)] for g in (1,2)]
    t='original' if arm=='A' else 'shifted'
    unseen=not first['seen_f' if arm=='A' else 'seen_g']
    return dict(arm=arm,seed=s,gap=unseen,back=second[t]['full'],changed=second['replaced'],
                partial=second[t]['part'],direct=first[t]['full'])


def check_clear(h,s):
    c=h[w.key(s,'O',1)]
    v=c['view']
    samples=[[],list(range(50)),list(range(50,100)),*book.targets(s)]
    require(c['replaced']==0 and all(show(w.check_field(c['case'],x))==show(v) for x in samples),
            'history enters erased step')
    for a in w.ARMS:
        here=h[w.key(s,a,1)]
        next_row=h[w.key(s,a,2)]
        same=w.check_field(dict(next_row['case'],arm='A'),here['answer']['picks'])
        require(next_row['view']==same,'different restored rule')
        require(len(set(same['fruit'])-set(w.rain(s,2)[:18]))==next_row['replaced'],'bad replacement count')


def class_pairs(h,seeds):
    pairs=[]
    for s in seeds:
        a,t=(h[w.key(s,k,2)] for k in 'AT')
        pairs.append((int(a['original']['full']),int(t['shifted']['full']),
                      int(a['shifted']['full']),int(t['original']['full'])))
    return pairs


def summary(h,which):
    h,seeds=available(h,which)
    n=len(seeds)
    complete=which=='all'
    for s in seeds:
        check_clear(h,s)
    lines=[f'# 清空一次，再让生长继续 · {title(which)}','',
           f'{n} 对起点，每对原位、平移和一次清零三路各延续两步，共 {len(h)} 个新会话。上游实访没有重复计数。','',
           '[事前约定](../PLAN.md) · [上游逐次记录](../../canopy/live/README.md) · [本组访问](../live/README.md) · [分析程序](../report.py)','',
           '## 末次开格还指向起点的位置吗？','',
           '| 第 2 步 A 减 T | 配对 | 胜 / 负 / 平 | 平均差 | 双侧 p |','|---|---:|---:|---:|---:|']
    pairs=class_pairs(h,seeds)
    for metric,tag in [('contrast','两位置开格差'),('whole','两位置整图差')]:
        z=book.compare(h,metric,2,seeds)
        require(z['n']==n,'incomplete comparison')
        lines.append(f"| {tag} | {n} | {exact(z)} | {decimals(z['mean'])} | {exact_p(z['p']) if complete else '分组不检验'} |")
    norm=book.compare(h,'contrast',2,seeds)['mean']/40
    lines+=['',f"把第一行除以 40，归一化平均差为 {norm:+.4f}。每份天气内，F 为原斜纹，G 为平移后的斜纹。先算本路开格覆盖 F 减覆盖 G 的格数，再作 A 减 T。第二行将格数改成完整选回该图的次数。",
           f"两边整图均找对 {sum(x and y for x,y,_,_ in pairs)} 对，仅 A 正确 {sum(x and not y for x,y,_,_ in pairs)} 对，仅 T 正确 {sum(y and not x for x,y,_,_ in pairs)} 对，都未找对 {sum(not x and not y for x,y,_,_ in pairs)} 对。A 选反 {sum(v[2] for v in pairs)} 次，T 选反 {sum(v[3] for v in pairs)} 次，已计入上述分类。",
           '两个事前比较各用 0.025 的门槛。' if complete else '全 24 对齐备再按事前门槛检验。','',
           '## 既看整图，也看只保留一部分的情况','',
           '| 路 | F 整图 | 仅 F 片段 | G 整图 | 仅 G 片段 | F 格减 G 格均值 | 空格比例差 | 可算的空格差 | 清空上一步平均替换的果子数 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for a in w.ARMS:
        for g in w.STEPS:
            z=[h[w.key(s,a,g)] for s in seeds]
            counts=[sum(r[t][v] for r in z) for t in ('original','shifted') for v in ('full','part')]
            stats=[decimals(mean(r[k] for r in z)) for k in ('contrast','blank')]
            stats+=[str(sum(r['blank'] is not None for r in z)),decimals(mean(r['replaced'] for r in z))]
            lines.append(f'| {a}{g} | '+' | '.join(map(str,counts+stats))+' |')
    lines+=['',f'O1 的 {n} 个现场全部经独立重算。把输入分别替换为空、互补的 50 格、F、G，读出的画面逐字节一致。O2 和 A2、T2 适用相同的生长函数。O 从未得到真实位置标签。清空不影响型号、数量、计价与天气。','',
            '空格比例差先在每张盘上算 F 内和 G 内无果处的选择比例，再做前者减后者。正负均以 F 为正方向，T 携带 G 时预期数值偏负。','',
            '## 第一步没有整图或有效子式，第二步还能回来吗？','',
            '| 路 | 出发数 | 第一步所有有效动作都没有 | 其中第二步完整回来 | 其中第二步只出现片段 | 完整回来但清除第一步也不会改变地貌 |',
            '|---|---:|---:|---:|---:|---:|']
    cases=[]
    for a in 'AT':
        v=[detect_gap(h,s,a) for s in seeds]
        z=[x for x in v if x['gap']]
        cases.extend(x for x in z if x['back'])
        lines.append(f"| {a} | {n} | {len(z)} | {sum(x['back'] for x in z)} | {sum(x['partial'] for x in z)} | {sum(x['back'] and not x['changed'] for x in z)} |")
    lines+=['','上表限 A 查 F、T 查 G。只说能回读的有效动作，不能排除其它近似条件或未记录的内部过程。','']
    if cases:
        for r in cases:
            p,q=[line(w.key(r['seed'],r['arm'],i)) for i in (1,2)]
            lines.append(f"- {p} → {q}。若第一步放弃，第二步会有 {r['changed']} 颗果子换位置。")
        lines.append('')
    else:
        lines+=['本组没有满足严格中断后整图回返的访问。','']
    lines+=['## 每一对的方向','',
            '每条路都先取命中 F 的格数减命中 G 的格数。最后两列分别是第 2 步的位置差和整图差。','',
            '| 天气 | A1 | T1 | O1 | A2 | T2 | O2 | 位置差 | 整图差 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in seeds:
        vals=[]
        for g in w.STEPS:
            for a in w.ARMS:
                k=w.key(s,a,g)
                vals.append(line(k).replace('['+k+']',f"[{h[k]['contrast']:+d}]"))
        for metric in ('contrast','whole'):
            vals.append(str(h[w.key(s,'A',2)][metric]-h[w.key(s,'T',2)][metric]))
        lines.append(f'| {s+1:02d} | '+' | '.join(vals)+' |')
    lines+=['',f'运行 `python3 -B -m silt.report {which}` 重算本页。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
