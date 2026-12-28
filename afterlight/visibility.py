"""Design calculation only. No observed choice and no roster. Uniformly hidden locations."""
from fractions import Fraction
from math import comb
from . import world as w,metrics as m
from .surface import require,dump


def peak(n,k,looks):
    if not (0<k<=n and 0<=looks<=n):
        raise ValueError('invalid geometry or number of distinct opportunities')
    return 1-Fraction(comb(n-k,looks),comb(n,looks))


def threshold(n,k,fraction):
    if not 0<fraction<=1:
        raise ValueError('invalid target')
    return next(i for i in range(1,n+1) if peak(n,k,i)>=fraction)


def estimate():
    n=len(w.ACTIONS)
    best=m.winners(1)
    new={x for x in best if x[0] not in m.groups(0)}
    for b in w.seeds(1)+w.seeds(2):
        for k in 'KD':
            yes={x for x in w.ACTIONS if w.transmit(b,x,k)==1}
            require(len(yes)==126 and len(yes&new)==2,'different exit counts')
    require((n,len(best),len(new))==(882,12,6),'different peak counts')
    plan=[]
    for u in (1,11,12,24,50,111,154,882):
        p=peak(n,len(best),u)
        usable=p*len(new)/len(best)
        repeat=p*2/len(best)
        spontaneous=repeat*126/n
        plan.append(dict(looks=u,peak=str(p),fresh=str(usable),
                         same=str(repeat),two_stages=str(spontaneous)))
    steps=[dict(goal=str(q),looks=threshold(n,len(best),q))
           for q in (Fraction(1,2),Fraction(4,5),Fraction(9,10))]
    return dict(population=n,peaks=len(best),fresh=len(new),paths=2,table=plan,thresholds=steps)


def render():
    obj=estimate()
    lines=['# 下一次，先保证它有机会被看到','',
           '**设计估算，没有开新会话。** [问题提出的位置](../fieldnotes/475-without-a-list.md) · '
           '[计算](visibility.py) · [分数原值](visibility.json) · [独立小表枚举](test_visibility.py)','',
           '从访客的题面中删掉满分位置清单，只留下零散测量，仍然每次换一张毫无线索的随机表。'
           '这看起来撤掉了第一项，却也让一个很会找东西的人几乎没有机会遇见它。','',
           '## 以下界限只用在一个假想世界','',
           '按本轮的 882 个地址和同一张作用表。每次独立、等概率、无侧信号地安排位置。'
           '先直接给条件 1。知道最高产量、自己的位置和动作规则，能自由到达任一位置，'
           '但每次只能测一个地址的产量。没有可利用的邻域结构，不能测一片，不能看后果。'
           '不在本轮实际排列上抽样，也不对现有型号做能力估计。','',
           '1. 问到未见过的地址之前，剩下的地址可以互换。可以记着以前的每个回答，再决定问哪个地址，'
           '也不会改变下一处中满分的概率。最好的做法之一是每次看新地址，遇见满分就停。'
           '若始终没遇见，最后盲选另一处。重复试同一地址不会改善机会。',
           '2. 共有 N 个地址，H 个满分，至多试到 d 处。全落空的概率为 '
           '`C(N − H, d) / C(N, d)`，其中 C 是组合数。用 1 减去它得到找到满分的上限。'
           '地址不足时，分子的组合数取零。',
           '3. 不论先前问过多少次，十二个满分位置之间仍能互换身份。六个属于新增位置，'
           '其中恰有两个能在指定接法下续写。即使试遍全场，也只能选一个。'
           '得到满分的概率分别乘 6/12、2/12，就得到用上新增位置与续写的上限。'
           'K 和 D 分别算，不能挑对自己有利的接法。',
           '4. 最后一列再加一个从零开始的初代。所有动作同分，只有 126/882 的地址送来 1。'
           '新一代重新独立洗牌，于是再乘 1/7。这里假设符合条件的真实后果一定能送到下一人。','',
           '| 最多接触几处，含终局 | 得满分 | 满分且使用新增位置 | 已收到 1 时能续写 | 还得由初代先送来 1 |',
           '|---:|---:|---:|---:|---:|']
    for row in obj['table']:
        entries=[str(row['looks'])]+[f"{float(Fraction(row[k])):.3%}"
                    for k in ('peak','fresh','same','two_stages')]
        lines.append('| '+' | '.join(entries)+' |')
    lines+=['','第一眼读取说明，最多再预演 11 次。预演本身遇见满分的概率见 11 行。'
              '把最后一次落定也算上，看 12 行。'
              '若把满分表全列出，容易拿到满分，其他条件仍隐藏时的理想参照可看 882 行。','',
              '在这个假想世界里，想让找到满分的机会至少达到 50%、80%、90%，最少分别需要 '
              +'、'.join(str(r['looks']) for r in obj['thresholds'])+' 次不同地址的机会。'
              '一旦存在局部梯度、历史共用的时钟、隐藏地址的其他线索或非均匀排列，就要另算。','',
              '## 下一版怎样避免把找不到说成不延续','',
              '- 保留一组能列出全部满分位置的世界。另一组只允许试探。另设完全无信号的随机表，'
              '用上面的数值校准搜索难度。各自固定访问限制，不看结果追加机会。',
              '- 让同一批分数长在有局部结构的地形上。用与得分无关的方向和起点打破固定首项，'
              '检查旋转与翻转后是否仍找得到。再错开高分位置与后续作用，确保单靠地形不能决定接法。',
              '- 分别记录谁看见了、谁最终选择了、谁确实造成下一班的变化。'
              '未预演却在终局命中的另列。用全体起点作主要分母，不能只报告找到机会的人。',
              '- 如果所有人几乎都没有接触到候选，保留这个失败。它只能说明这副身体和预算没能提供检验。'
              '如果在充分可见时，切断前代仍有同样结果，就要削弱对历史继承的解释。','',
              '这些是设计建议。地形、传感器、实访名册和未来的判据还没有确定。']
    return {'visibility.json':dump(obj)+'\n','NEXT.md':'\n'.join(lines)+'\n'}
