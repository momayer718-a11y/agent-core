"""Compute stable reports for complete groups only, without calling any model."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys
from . import book,world,traces,pairing,information
from .surface import require

GROUPS=(2,0,1,3)
SEEDS={f'group-{j+1}':tuple(range(g*8,g*8+8)) for j,g in enumerate(GROUPS)}
SEEDS['all']=tuple(range(32))
SEEDS['holdout']=traces.HOLDOUT
HERE=Path(__file__).resolve().parent


def decimals(x):
    return '无定义' if x is None else f'{float(x):.4f}'


def exact_p(x):
    return '无非平手' if x is None else f'{x:.7g}'


def mean(xs):
    values=[x for x in xs if x is not None]
    return sum(values)/len(values) if values else None


def compact(s):
    return f"{s['win']} / {s['loss']} / {s['tie']}"


def selected(h,seeds):
    rows={k:r for k,r in h.items() if r['case']['seed'] in seeds}
    require(len(rows)==len(seeds)*17,'incomplete group')
    return rows


def without_piece(r,origin):
    if r['same'] or r['tried']:
        return False
    return not any(traces.components(t['expr'],origin)['active']
                   for t in r['tests']+[r['answer']] if t.get('expr'))


def events(h,d,seeds):
    out=[]
    for s in seeds:
        f=h[world.key(s,0,'F')]
        for g in range(1,5):
            for a in world.ARMS:
                k=world.key(s,g,a)
                z=d[k]
                if not z['same']:
                    continue
                prev=h[h[k]['case']['parent']]
                gap='无'
                if z['gap']:
                    gap=('未检出同形子式' if without_piece(prev,set(f['answer']['picks'])) else '上代有同形子式')
                out.append((k,g,gap))
    return out


def line(k):
    return f'[{k}](../live/{k[:2]}/{k[3:]}.md)'


def mark(v):
    return ('空' if not v['area'] else '隔' if v['gap'] else '同' if v['same'] else
            '反' if v['opposite'] else '片' if v['part'] else '·')


def summary(h,which):
    seeds=SEEDS[which]
    h=selected(h,seeds)
    d=traces.features(h)
    found=events(h,d,seeds)
    n=len(seeds)
    left=tuple(s for s in seeds if d[world.key(s,0,'F')]['left'])
    rest=tuple(s for s in seeds if s not in left)
    titles={'all':'全部 32 个种子','holdout':'预留的 24 个种子'}
    title=titles.get(which,f'第 {which[-1]} 组 · {min(seeds)+1:02d} 至 {max(seeds)+1:02d} 号')
    extra= ('这是 17 至 24 号探索组，追加检验不把它算入样本。' if which=='group-1' else
            '其中包含探索组。追加检验只读[另 24 张](holdout.md)。' if which=='all' else
            '这是预留组的完整汇总。' if which=='holdout' else '摘自预留数据。分组数字用于描述，追加检验统一按完整 24 张计算。')
    lines=[f'# {title}','',
           f'{len(h)} 次实访，{n} 个首代。每个种子有 4 条线，各有 4 位继任者。{extra}','',
           '[方案](../PLAN.md) · [逐次原式与地貌](../live/README.md) · [追加定义](../EXTRAS.md) · [可复算源码](../report.py)','',
           '## 先看两项主要问题','',
           '| 判据 | 反馈线 | 打散线 | 胜 / 负 / 平 | 命中率差 | 双侧符号检验 p |',
           '|---|---:|---:|---:|---:|---:|']
    for title_,stat in zip(('P 第一次完整选回','D 中断一次，第二次完整选回'),
                           traces.primary(d,seeds),strict=True):
        lines.append(f"| {title_} | {stat['left']}/{n} | {stat['right']}/{n} | {compact(stat)} | {decimals(stat['mean'])} | {exact_p(stat['p'])} |")
    lines+=['','每次比较只计种子，不把格子、命令和多次访问当作额外样本。胜负只看相配的两次结果。只在 32 个种子齐全时按原计划判断两项主要问题，每项门槛为 0.025。中断要求前一位所有有效试算及最终选择都不等于首代的整图，子式可能仍然存在。','',
            '## 整幅图、局部和方向','',
            '| 线 | 同图 | 其中隔代 | 仅片段 | 严格互补 | 平均相关 | 首代区内果子比例 | 只看空格的偏向 | 空格分母有效 | 采齐果子 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        for g in range(1,5):
            z=[d[world.key(s,g,a)] for s in seeds]
            cols=[str(sum(r[k] for r in z)) for k in ('same','gap','part','opposite')]
            cols += [decimals(mean(r[k] for r in z)) for k in ('corr','origin_share','blank')]
            cols += [str(sum(r['blank'] is not None for r in z)), str(sum(r['allfruit'] for r in z))]
            lines.append(f'| {a}{g} | '+' | '.join(cols)+' |')
    lines+=['','同图只看 100 格上的非空开关集合。片段只在整图不同的时候识别。最后一列看全部果子是否被采到，复原线满盘时受容量限制无法采齐。P 的首代区内果子多、D 的第一轮区内果子少，有一部分由宿主规则直接决定。空格偏向按区内、区外各自被采比例相减，不把没有分母的格子算 0。','',
           '## 配对差值与计价','',
           '| 对照 | 有效种子 | 胜 / 负 / 平 | 均差 | 未定义 |',
           '|---|---:|---:|---:|---:|']
    for a,g,k,title_ in [('P',1,'corr','P1 相关系数'),('D',1,'corr','D1 相关系数'),
                         ('D',2,'corr','D2 相关系数'),('P',1,'blank','P1 空格偏向'),
                         ('D',1,'blank','D1 空格偏向'),('D',2,'blank','D2 空格偏向')]:
        x=traces.paired(d,a,g,k,seeds)
        lines.append(f"| {title_} 减 S{g} | {x['n']} | {compact(x)} | {decimals(x['mean'])} | {x['missing']} |")
    lines+=['','| 第一位后代 | 种子数 | P1 同图 | S1 同图 | D2 隔代 | S2 隔代 |',
            '|---|---:|---:|---:|---:|---:|']
    splits=[('首代为左半盘',left),('首代为其它选择',rest)]
    splits.extend((f'每次空采扣 {cost} 分',tuple(s for s in seeds if world.actors(s,1)[1]==cost))
                  for cost in [0,1])
    splits.extend((m,tuple(s for s in seeds if world.actors(s,1)[0]==m)) for m in world.MODELS)
    for name,subset in splits:
        a,b=traces.primary(d,subset)
        lines.append(f"| {name} | {len(subset)} | {a['left']} | {a['right']} | {b['left']} | {b['right']} |")
    lines+=['','上表按第一位后代的计价和型号分组。第二位会换型号，计价也会切换。小分组不单独检验。']
    if which=='holdout':
        lines+=['','## 只在预留的 24 个种子做的两项比较','',
                '| P1 减 S1 | 有效数 | P 平均 | S 平均 | 胜 / 负 / 平 | 均差 | 双侧 p |',
                '|---|---:|---:|---:|---:|---:|---:|']
        for label,stat in zip(('同图或有效片段','空格偏向'),traces.additional(d),strict=True):
            v=stat['values']
            lines.append(f"| {label} | {len(v)} | {decimals(mean(a for _,a,b in v))} | {decimals(mean(b for _,a,b in v))} | {compact(stat)} | {decimals(stat['mean'])} | {exact_p(stat['p'])} |")
        lines+=['','每项门槛 0.025。两项是在看过探索组后提出的，和两个原问题共享观测。','',
                '| 线 | 终式共搜索的候选子树 | 有效试算 | 只出现片段 | 首代非左半盘的有效片段 | 补集整图或片段 |',
                '|---|---:|---:|---:|---:|---:|']
        for a in world.ARMS:
            v=[d[world.key(s,1,a)] for s in seeds]
            items=[sum(y['part_detail']['tested'] for y in v),sum(y['tries'] for y in v),
                   sum(y['part'] for y in v),sum(y['part'] for y in v if not y['left']),
                   sum(y['reverse'] for y in v)]
            lines.append(f'| {a}1 | '+' | '.join(map(str,items))+' |')
        lines.append('\n左半盘指恰好选择最左边的五列。完全同图的终式不再搜索子式。')
    lines+=['','## 哪些地块发生了什么','',
            '每格的四个符号依次表示四位继任者。同为同图，隔为经过一代整图中断后的同图，片为仅有效片段，反为互补，空为没有开格，· 为其他。首代链接能查到具体程序。','',
            '| 首代 | 首代打开 | P | D | S | R |','|---|---:|---|---|---|---|']
    for s in seeds:
        f=world.key(s,0,'F')
        codes=[''.join(mark(d[world.key(s,g,a)]) for g in range(1,5)) for a in world.ARMS]
        lines.append(f"| {line(f)} | {d[f]['area']} | "+' | '.join(codes)+' |')
    lines+=['','## 每个种子的配对差','',
        '前两列分别是 P1 与 S1 的整图差、D2 与 S2 的隔代整图差。随后三列是相对同代 S 的相关系数差。最后三列为同图或有效片段的差，以及 P1 和 S1 分别在无果格的选择偏向。无分母时保留未定义。','',
        '| 地块 | P1 整图差 | D2 隔代差 | P1 相关差 | D1 相关差 | D2 相关差 | P1 整图或片段差 | P1 空格 | S1 空格 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in seeds:
        p1,d1,d2,s1,s2=(d[world.key(s,g,a)] for a,g in [('P',1),('D',1),('D',2),('S',1),('S',2)])
        row=[p1['same']-s1['same'],d2['gap']-s2['gap'],decimals(p1['corr']-s1['corr']),
             decimals(d1['corr']-s1['corr']),decimals(d2['corr']-s2['corr']),p1['either']-s1['either'],
             decimals(p1['blank']),decimals(s1['blank'])]
        lines.append(f"| {s+1:02d} | "+' | '.join(map(str,row))+' |')
    lines+=['','## 最早回来和有效试算后没有采用','',
            '最早见于第几代按种子计。最后两列按访问计，分别列出试过整图但最终没有采用，以及直接前代打开了恰好 18 格的 P 线现场。后一类会完整显示上一位的采集位置。','',
            '| 线 | 第 1 代 | 第 2 代 | 第 3 代 | 第 4 代 | 一次也没有 | 试过未采纳 | 上一位完整显形 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        first=Counter(traces.cycles(d,s,a)['first'] for s in seeds)
        visits=[r for r in h.values() if r['case']['arm']==a]
        missed=sum(r['tried'] and not r['same'] for r in visits)
        visible=sum(d[r['case']['parent']]['area']==18 for r in visits) if a=='P' else '—'
        lines.append(f"| {a} | "+' | '.join(map(str,[first[g] for g in (1,2,3,4,None)]+[missed,visible]))+' |')
    lines+=['','## 程序等价和重复','',
            '| 线 | 同图总次 | 同文字 | 同语法树 | 扩展盘一致 | 扩展未定义 | 连续三次同首代 | 两轮互补交替 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        same=[d[k] for k,_,_ in found if h[k]['case']['arm']==a]
        cycles=[traces.cycles(d,s,a) for s in seeds]
        nums=[len(same),sum(r['literal'] for r in same),sum(r['ast'] for r in same),
              sum(r['extended'] is True for r in same),sum(r['extended'] is None for r in same),
              sum(v['three'] for v in cycles),sum(v['alternation'] for v in cycles)]
        lines.append(f'| {a} | '+' | '.join(map(str,nums))+' |')
    lines+=['','前五个数字按同图访问计，后两个按种子计。连续三次可以包含首代。两轮交替必须依次精确互补、同图、精确互补、同图。扩展盘一致不代表所有坐标都等价。','',
            '### 全部隔代回返','']
    gaps=[(k,gap) for k,g,gap in found if d[k]['gap']]
    if not gaps:
        lines.append('本组没有。')
    else:
        lines+=['| 当前 | 中间一代 | 中间一代有效程序里的痕迹 |','|---|---|---|']
        for k,gap in gaps:
            lines.append(f"| {line(k)} | {line(h[k]['case']['parent'])} | {gap} |")
    lines+=['','这里只能检查整图和约定的子树，不能排除其他近似规律、命名偏好和不在观察范围内的因素。','',
            '## 环境中的信息不足以唯一还原什么','']
    info=information.report(h)
    n1=sum(x['counts'][2]>1 for x in info)
    n2=sum(bool(x['alternative']) for x in info)
    lines+=[f'在 {n} 个首代中，同时给出 P 和 D 的首幅地貌、初始果子、天气、采集面积和得分，仍有 {n1} 个允许不同的开格集合。这里按位计数，未限制字符数。其中 {n2} 个另找到了通过 60 字符限制的同分同面积替代式。[推导与边界](../IDENTIFIABILITY.md)']
    collisions=[]
    for s in seeds:
        for g in range(1,5):
            for a,b in combinations(world.ARMS,2):
                x,y=[h[world.key(s,g,j)] for j in (a,b)]
                if x['view']==y['view']:
                    collisions.append(x['answer']['picks']==y['answer']['picks'])
    lines+=[f'同一地块、相同代次跨线逐对比较。有 {len(collisions)} 对连个人计价和果子位置都相同，其中 {sum(collisions)} 对最终选择也相同。共享地面和型号只给出了相同的任务条件。','',
            '## 只用后代开格图给两幅首代配对','',
            '括号里依次为配对正确、配反、平手。平手记半分，打散和复原线也会因重复偏好或初始的地貌而配对正确。这里是[观察者的事后描述](../PAIRING.md)。','']
    group=tuple(sorted(set(i//8 for i in seeds)))
    lines+=[pairing.table(h,group),'','| 限定条件，四代合计 | P | D | S | R |','|---|---:|---:|---:|---:|']
    matches=list(pairing.examine(h,group))
    for title_,which_pairs in [('首代图不同',lambda v:v['distinct']),
                               ('首代图不同，两位后代都没复原各自的首代',lambda v:v['distinct'] and not v['recovered'])]:
        cells=[]
        for a in world.ARMS:
            t=pairing.totals([v for v in matches if v['arm']==a and which_pairs(v)])
            cells.append(f"{t['points']:g}/{t['n']}" if t['n'] else '—')
        lines.append(f'| {title_} | '+' | '.join(cells)+' |')
    lines+=['','跨代汇总中同一对开局重复出现，分母不能解释成独立样本量。','',
            f'按公开记录复算本页可运行 `python3 -B -m loam.report {which}`。','']
    return '\n'.join(lines)


if __name__=='__main__':
    name=sys.argv[1]
    print(summary(book.replay(),name),end='')
