"""Which part of suitable conditions is forced? Test every step against its direct predecessor."""
import sys
from . import book,world,report,advantage
from .surface import require


def compare(h,s,g,arm):
    current=world.key(s,g,arm if g else 'F')
    prev=world.key(s,g-1,arm if g>1 else 'F') if g else None
    later=world.key(s,g+1,arm)
    p,r,q=(h.get(prev),h[current],h[later])
    x=set(r['answer']['picks'])
    y=set(q['answer']['picks'])
    crop=q['view']
    require(crop==world.view(q['case'],x),'wrong actual soil')
    encounter=len(x&set(crop['fruit']))
    if arm=='P':
        require(encounter==min(18,len(x)),'priority promise')
    if arm=='D':
        require(encounter==0,'depletion promise')
    payoff=advantage.points(r['info']['end'],crop)[1]
    cap=min(50,len(crop['fruit']))*(10 if crop['cost'] else 1)
    row=dict(current=current,later=later,arm=arm,gen=g,prev=prev,area=len(x),
             score=r['answer']['score'],repeat=bool(x and x==y),
             allfruit=bool(set(crop['fruit'])<=x),optimal=payoff==cap,encounter=encounter,
             payoff=payoff,next_score=q['answer']['score'])
    if p:
        prevset=set(p['answer']['picks'])
        original=advantage.points(p['info']['end'],r['view'])[1]
        compare_crop=world.view(q['case'],prevset)
        neutral=world.view(q['case'],[])
        n,z=advantage.points(r['info']['end'],compare_crop)
        m,u=advantage.points(r['info']['end'],neutral)
        if arm in 'RS':
            require(neutral==compare_crop==crop,'broken control')
        if arm=='P':
            require(n<=encounter and m<=encounter,'repeating cannot harvest more than priority')
        row.update(previous_score=original,different=bool(x and x!=prevset),
                   cost=original-row['score'],alternative_n=n,alternative_score=z,
                   neutral_n=m,neutral_score=u)
    return row


def study(h,seeds):
    return [compare(h,s,g,a) for s in seeds for a in world.ARMS for g in range(4)]


def summary(h,which):
    seeds=report.SEEDS[which]
    h=report.selected(h,seeds)
    v=study(h,seeds)
    lines=['# 适合再次使用，和真的再次使用','',
           '[提出问题的实例](../../fieldnotes/032-change.md) · [程序](../reuse.py) · [判别与边界](../REUSE.md)','',
           '这张表只对照直接前代。每路每个种子有 4 次交接。重复只按完整非空开格集合判断。下一代能得满分指把直接前代的程序拿来就可以达到本地绝对上限，不排除别的开法也能做到。','',
           '| 路 | 交接 | 原样能采齐 | 原样能满分 | 实际选回 | 能满分且选回 | 能满分但未选回 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for a in world.ARMS:
        z=[r for r in v if r['arm']==a]
        cols=[len(z)]+[sum(r[k] for r in z) for k in ('allfruit','optimal','repeat')]+[
              sum(r['optimal'] and r['repeat'] for r in z),sum(r['optimal'] and not r['repeat'] for r in z)]
        lines.append(f'| {a} | '+' | '.join(map(str,cols))+' |')
    lines+=['','## 中间三位换了采法以后','',
            '只看本代打开非空、与上一位实际选择不同的程序。“少得”是上一位的旧程序放到本代会得更高分。接下来检验下一位有没有选回本代的新程序。计价按各自当时的面板，跨代不比较分数绝对大小。','',
            '| 路 | 换采法 | 少得 | 其中下一位重写 | 同分 | 其中下一位重写 | 多得 | 其中下一位重写 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    new=[r for r in v if r['gen'] and r['different']]
    for a in world.ARMS:
        changed=[r for r in new if r['arm']==a]
        cols=[len(changed)]
        for f in (lambda d:d>0,lambda d:d==0,lambda d:d<0):
            z=[r for r in changed if f(r['cost'])]
            cols+=[len(z),sum(r['repeat'] for r in z)]
        lines.append(f'| {a} | '+' | '.join(map(str,cols))+' |')
    lines+=['','## 新程序下一次完整出现的所有位置','',
            '第一对分数在本代比较新、旧两条规则。后三列都只运行新程序，分别在本代实选、假如本代沿用上一位、假如本代放弃所生成的下一幅地面上，列出果数与括号内的本地得分。','',
            '| 本代 | 下一位 | 本代实得 | 沿用可得 | 实际下一盘 | 改成沿用 | 改成放弃 |',
            '|---|---|---:|---:|---:|---:|---:|']
    events=[z for z in new if z['repeat']]
    for r in events:
        lines.append(f"| {report.line(r['current'])} | {report.line(r['later'])} | {r['score']} | {r['previous_score']} | "
                     f"{r['encounter']}（{r['payoff']}） | {r['alternative_n']}（{r['alternative_score']}） | {r['neutral_n']}（{r['neutral_score']}） |")
    if not events:
        lines.append('| 无 | — | — | — | — | — | — |')
    lines+=['','四路从同一次开局动作分出。复原线始终保留初始地貌。不同代次可能共享同一开局和同一个表达式，次数只用于核对实例。','',
            f'运行 `python3 -B -m loam.reuse {which}` 重算。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(summary(book.replay(),sys.argv[1]),end='')
