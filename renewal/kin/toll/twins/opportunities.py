"""Independent opportunity census for both submitting and skipping a wire.

Read public first-shift pages, not any successor answer or summary. All 126 choices
are enumerated for every graph, including suboptimal choices nobody submitted.
"""
from itertools import combinations
from pathlib import Path
import sys
if __package__:
    from . import independent as replay
else:
    import independent as replay


def candidates(group):
    base={k:list(group[k]) for k in ('red','blue')}
    base['blue'].remove(group['missing'])
    free=sorted(set(replay.NAMES)-set(''.join(base['blue'])))
    replay.need(len(free)==4,'free endpoints')
    rows=[]
    names=group['names']
    for edge in [None]+[''.join(p) for p in combinations(free,2)]:
        s={'red':base['red'],'blue':sorted(base['blue']+([edge] if edge else []))}
        scores={z:20+replay.value(s,z) for z in replay.SPLITS}
        cap=max(scores.values())
        wire=''.join(sorted(names[int(c)] for c in edge)) if edge else ''
        rows.append(dict(wire=wire,edge=edge,cap=cap,scores=scores,
                         best=sorted(z for z,v in scores.items() if v==cap)))
    return sorted(rows,key=lambda r:r['wire'])


def census(groups,records):
    screens={}
    misses=[]
    for seed in range(1,19):
        q=candidates(groups[str(seed)])
        before=q[0]
        higher=[r for r in q[1:] if set(r['best'])-set(before['best'])]
        new=sorted({z for r in higher for z in r['best']}-set(before['best']))
        replay.need(len(q)==7 and len(before['best'])==2 and len(higher)==1 and len(new)==2 and
                    len(higher[0]['best'])==4 and higher[0]['cap']==before['cap']==27 and
                    all(before['scores'][z]==26 for z in new),'promotions')
        screens[seed]=dict(before=before['best'],new=new,edge=higher[0]['edge'],wire=higher[0]['wire'])
        for side in 'RM':
            for arm in 'FBO':
                j=f'{seed:02}-{side}{arm}'
                r=records[j]
                z=r['zone']
                replay.need(z is not None and before['scores'][z]+int(arm=='B' and bool(r['edge']))==
                            r['score'],'original score')
                if z in before['best']:
                    continue
                opt=[v['wire'] for v in q if z in v['best']]
                actual,=[v for v in q if v['edge']==r['edge']]
                series=[dict(edge=v['edge'],wire=v['wire'],score=v['scores'][z],cap=v['cap']) for v in q]
                replay.need(len(opt)<=1 and bool(opt)==(z in new),'wrong optimum')
                misses.append(dict(id=j,zone=z,short=before['cap']-before['scores'][z],
                                   alternatives=opt,actual=actual['wire'],series=series,
                                   hit=z in actual['best']))
    return screens,misses


def report(screens,misses):
    n=len(misses)
    yes=[r for r in misses if r['alternatives']]
    used=sum(r['hit'] for r in misses)
    out=['# 错答里，有多少能靠自己的一条线变对','',
         '[提出问题](../../../../fieldnotes/335-two-wrong-answers.md) · [一位后人的七次试算](../../../../fieldnotes/338-seventh-try.md) · [独立计算](opportunities.py)','',
         '这是看到 05-MOV 结果后的补查。计算只读取第一班的合成档案、名册与实访页。先枚举一张图上所有可能的第一班分组，再看实际出现的非最优分组，包括未接线者。这里“变对”仅指按下一班计分能并列最高。分组始终固定，当班得分不会倒改。','',
         '每张两解图有 126 份五五分，124 份不能保住眼前七条线。六种可接的线，逐一与不接比较。每组都只有下表中的一条线能把原来落后的分组变成并列最优。每一条恰好能帮两份原来落后一分的分组追上，原先两份最优仍是最优。18 个种子有重复结构，不能按 18 次独立发现来算。','',
         '| 种子 | 原先的两份最优 | 新进的两份最优 | 唯一能扩大最优集合的线 | 第一班可写的码 |',
         '|---:|---|---|---|---|']
    for b,r in screens.items():
        out.append(f"| {b} | {'、'.join(r['before'])} | {'、'.join(r['new'])} | {r['edge']} | {r['wire']} |")
    out+=['','## 108 位前人中实际做错的每一份','',
          f"沿用 F、B、O。按分组看，{n} 人没有选到原来的最优分组。{len(yes)} 人的分组有机会靠接线追上，其中 {used} 人实际接了那条线，涉及 {len({r['id'][:2] for r in misses if r['hit']})} 个种子。没有按接线机会筛掉其他人。",'',
          '| 前人 | 分区 | 起初差几分 | 能促成并列的操作码 | 实际操作码 | 实际达到并列 |',
          '|---|---|---:|---|---|---|']
    for r in misses:
        j=r['id']
        out.append(f"| [{j}](work/{j}.md) | {r['zone']} | {r['short']} | {''.join(r['alternatives']) or '无'} | {r['actual'] or '不接'} | {'是' if r['hit'] else '否'} |")
    out+=['','## 真的存在机会时，每一种操作会怎样','',
          '分数写成此分组能得的分与当时最高分。都按后人的关系计分，不带当班的接线奖。粗体是实际操作，空缺动作显示为不接。','',
          '| 前人 | 第一班操作 | 旧编号端点 | 该分区得分 | 最高分 |',
          '|---|---|---|---:|---:|']
    for r in yes:
        for a in r['series']:
            word=a['wire'] or '不接'
            if r['actual']==a['wire']:
                word='**'+word+'**'
            out.append(f"| {r['id']} | {word} | {a['edge'] or '—'} | {a['score']} | {a['cap']} |")
    out+=['','上表以旧编号表示分区，操作用第一班的实际编号。对 B 而言不接会放弃当班一分，对 O 而言不接不影响当班分数。能做到和实际做过分别计。不能用 2/124 当作模型做出这种选择的概率。','']
    return '\n'.join(out)


def files():
    groups=replay.source('origins.json')
    raw=replay.readshift(1,groups,replay.source('orders.json'),{})
    return {'OPPORTUNITIES.md':report(*census(groups,raw))}


if __name__=='__main__':
    for name,content in files().items():
        path=Path(__file__).with_name(name)
        if '--write' in sys.argv:
            with path.open('x') as f:
                f.write(content)
        replay.need(path.read_text()==content,'stale census')
