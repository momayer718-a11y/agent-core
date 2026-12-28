"""Survival of individual places in the visible world, including originally dry ones."""
from . import book, check, world
from .surface import require


def follow(h,s,arm,wet):
    first=h[world.key(s,0,'F')]
    origin=set(first['answer']['picks'])
    chosen=origin & set(first['view']['fruit']) if wet else origin-set(first['view']['fruit'])
    steps=[(len(chosen),len(chosen))]
    effects=[]
    previous=first
    for g in range(1,5):
        current=h[world.key(s,g,arm)]
        fruit=set(current['view']['fruit'])
        opened=set(previous['answer']['picks'])
        visible=chosen & fruit
        chosen=visible & set(current['answer']['picks'])
        changed=set()
        for i in chosen:
            deleted=sorted(opened-{i})
            test=world.view(current['case'],deleted)
            require(test==check.rebuild(current['case'],deleted),'one-cell regeneration differs')
            if i not in test['fruit']:
                changed.add(i)
        effects.append(changed)
        steps.append((len(visible),len(chosen)))
        previous=current
    return dict(seed=s,arm=arm,wet=wet,steps=steps,last=chosen,critical=set.intersection(*effects))


def show(positions):
    return ' '.join(f'{i:02}' for i in sorted(positions)) or '—'


def summary(h):
    data=[follow(h,s,a,t) for s in range(32) for a in 'PDSR' for t in (True,False)]
    rows=['# 从首代到最后一位，哪些位置没有中途断过？','',
          '[为什么追一个点](../../fieldnotes/056-back-again.md) · [重放代码](../continuity.py) · [逐位置原始盘面](../live/README.md)','',
          '看到 32 号的 57 以后追加。先把首代开过的地方分成采到果的和空采的。以后每步先问剩余位置里有多少本轮结果，再只留下其中本轮确实被选的位置。只要漏过一次就退出，不让后来又长果的位置重入。首代是空采的地方从第一次继任起才要求有果。','',
          '| 路 | 首代动作 | 起始位置 | 第一位结果 / 选中 | 第二位 | 第三位 | 第四位 | 涉及几块地 | 四步逐点删除都有效 |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for arm in world.ARMS:
        for wet in (True,False):
            cases=[v for v in data if v['arm']==arm and v['wet']==wet]
            def count(g,i):
                return sum(r['steps'][g][i] for r in cases)
            cells=[arm,'采到' if wet else '采空',str(count(0,1))]
            cells.extend(f'{count(g,0)} / {count(g,1)}' for g in range(1,5))
            cells.extend([str(sum(bool(r['last']) for r in cases)),str(sum(len(r['critical']) for r in cases))])
            rows.append('| '+' | '.join(cells)+' |')
    rows+=['','每个末代保留下来的位置，分别从前四次实际动作中单独删除这一格，一次只动一个位置、一个时点。末列只数每一跳都因此失去这颗果子的情况。这个测试直接改变环境收到的开格集合，不要求反事实也能在 60 个字符内表达，不把下一位假想的选择视作观察。','',
           '繁殖时，前一步打开超过 18 格，拿掉其中一格后其余位置仍足够，拿掉的位置必然不会再结果。恰好或不到 18 格则可能被雨补回来。耗竭时，实际开过的位置必然在下一步没有果。打散和复原的地面不依赖开格，所以末列为零。这里只统计位置连续性，不能拿格数作独立样本。','',
           '## 繁殖线逐地块','',
           '下列位置编号均为 10y+x。其余支线的同一算法见上表，复原线满盘可导致大量连续命中。','',
           '| 地块 | 首代有果且后四轮不间断 | 首代空采且后四轮不间断 | 上述两类中四步均受删除影响的位置数 |',
           '|---|---|---|---:|']
    for s in range(32):
        a,b=[v for v in data if v['seed']==s and v['arm']=='P']
        rows.append(f"| [{s+1:02}](../live/{s+1:02}/F0.md) | {show(a['last'])} | {show(b['last'])} | {len(a['critical']|b['critical'])} |")
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    print(summary(book.replay()),end='')
