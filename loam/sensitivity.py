"""Descriptive robustness diagnostics. They never replace the full matched analyses."""
import json
from pathlib import Path
from . import book,world,traces,report
from .surface import require

HALVES=[frozenset(i for i in range(100) if (i%10<5 if axis==0 else i//10<5)==near)
        for axis in (0,1) for near in (True,False)]


def phases(h,s):
    return frozenset(h[world.key(s,0,'F')]['answer']['picks'])


def dependencies(s,level):
    keys={world.key(s,0,'F')}
    if level in ('p','both'):
        keys.update(world.key(s,1,k) for k in 'PS')
    if level in ('d','both'):
        keys.update(world.key(s,g,k) for k in 'DS' for g in (1,2))
    return keys


def samples(h,technical):
    seeds=tuple(range(world.BLOCKS))
    reject={k for k,r in h.items() if r['info']['reject']}
    def pre(label,fn):
        return (label,tuple(s for s in seeds if fn(s)))
    return [
        ('全部',seeds),
        pre('首代满盘',lambda s:len(world.original(s))==100),
        pre('首代稀疏',lambda s:len(world.original(s))==18),
        pre('排除首代恰选左半盘',lambda s:phases(h,s)!=HALVES[0]),
        pre('排除首代恰选上下左右任意半盘',lambda s:phases(h,s) not in HALVES),
        pre('排除首代面积恰为 18',lambda s:len(phases(h,s))!=18),
        pre('两项主要路径均无技术事件',lambda s:not dependencies(s,'both')&technical),
        pre('主要路径也无面板拒绝',lambda s:not dependencies(s,'both')&(technical|reject)),
        pre('该种子所有访问均无技术事件',lambda s:not any(k.startswith(f'{s+1:02d}-') for k in technical)),
        pre('单独剔除出现入口越界尝试的 09 号整组',lambda s:s!=8),
        pre('同时剔除出现入口越界尝试的 09 与 32 号整组',lambda s:s not in (8,31))
    ]


def contrast(d,arm,g,key,seeds):
    a=traces.paired(d,arm,g,key,seeds)
    return f"{a['n']}（{report.compact(a)}，{report.decimals(a['mean'])}）"


def summary(h,events):
    require(len(h)==world.TOTAL and set(events)<=h.keys(),'missing visits')
    d=traces.features(h)
    lines=['# 哪些条件改变了读数？','',
           '事后核查。所有访问仍保留在[主要报告](results/all.md)和[预留组](results/holdout.md)，这里按不同条件单独复算，看看有无少量地块主导差异。没有重做筛选后的显著性检验。','',
           '各格依次是有效配对数、胜 / 负 / 平、均差。无果格的偏向需要首代区内与区外都还有空格可选，分母可能更小。最后两列仅保留事先留出的 24 个地块中符合条件者。','',
           '| 纳入哪些首代 | P1 整图减 S1 | D2 隔代减 S2 | 预留 P1 整图或片段减 S1 | 预留 P1 空格偏向减 S1 |',
           '|---|---:|---:|---:|---:|']
    for label,seeds in samples(h,set(events)):
        later=tuple(s for s in seeds if s in traces.HOLDOUT)
        results=[contrast(d,*spec) for spec in [('P',1,'same',seeds),('D',2,'gap',seeds),
                                                ('P',1,'either',later),('P',1,'blank',later)]]
        lines.append(f'| {label} | '+' | '.join(results)+' |')
    lines+=['','主要路径指 F0、P1、S1、D1、D2、S2 的并集。终端失败、操作上限提示、入口已关闭提示、原会话重试以及前后代会话时间交叠都列为技术事件。面板内主动拒绝的输入另列。切掉整块地是一种保守处理，不表示技术事件必然污染了所有支线。','',
            '## 去掉任意一个种子','',
            '| 比较 | 逐一去掉一块后的均差范围 |','|---|---:|']
    all_seeds=tuple(range(world.BLOCKS))
    for tag,a,g,key,seeds in [('直接完整','P',1,'same',all_seeds),('中断后完整','D',2,'gap',all_seeds),
                               ('预留整图或片段','P',1,'either',traces.HOLDOUT),
                               ('预留空格偏向','P',1,'blank',traces.HOLDOUT)]:
        diffs=[traces.paired(d,a,g,key,tuple(j for j in seeds if j!=i))['mean'] for i in seeds]
        ok=[v for v in diffs if v is not None]
        interval=f'{min(ok):+.4f} 到 {max(ok):+.4f}' if ok else '无定义'
        lines.append(f'| {tag} | {interval} |')
    lines+=['','去掉一个种子用于查看个例影响，不是置信区间。固定倾向、开局复用、模型间相关性和清单发放顺序都不会因此消失。','',
            '[技术事件明细](VERIFIED.md) · [代码](sensitivity.py) · 运行 `python3 -B -m loam.sensitivity` 可重放。','']
    return '\n'.join(lines)


if __name__=='__main__':
    stats=json.loads((Path(__file__).resolve().parent/'receipts.json').read_text())
    print(summary(book.replay(),set(stats['technical'])|set(stats['turn_overlap'])),end='')
