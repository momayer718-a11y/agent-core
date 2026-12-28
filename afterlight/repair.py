"""For every observed second-generation miss, replace only that choice by each maximizer."""
from . import world as w,pages,metrics as m
from .surface import require,dump
from .report import sample_link


def inspect(parent,child):
    c=parent['case']
    b,k,e=c['seed'],c['task'],c['incident']
    d=child['case']
    require(w.phase(c['gen'])==2 and w.parent(d['gen'],d['seed'],d['task'])==c['id'],'wrong child')
    actual=w.action(parent)
    held=w.action(child)
    def score(action,incident):
        return w.dose(action,incident) if action is not None else 0
    require(actual not in m.winners(e),'requires missed peak')
    def after(a):
        out=w.transmit(b,a,k)
        high=max(w.dose(x,out) for x in w.ACTIONS)
        gain=score(held,out)
        return dict(output=out,score=gain,high=high,peak=gain==high)
    real=after(actual)
    require(real['output']==child['case']['incident'] and real['score']==child['answer']['score'] and
            real['high']==max(child['view']['dust']),'wrong recorded effect')
    cand=[]
    for t in parent['view']['sight']:
        act=w.steps(b,2)[t]
        if act in m.winners(e):
            cand.append(dict(at=t,**after(act)))
    require(len(cand)==len(m.winners(e)) and cand,'empty repairs')
    qty=sum(v['peak'] for v in cand)
    return dict(id=c['id'],next=child['case']['id'],miss=parent['answer']['parts'],
                held=child['answer']['parts'],base=real,repairs=cand,peaks=qty,
                needed=real['peak'] and qty==0,uniform_help=not real['peak'] and qty==len(cand))


def study(h,a):
    rows=[]
    n=0
    for b in w.seeds(a):
        g=w.waves(a)[1]
        for k in w.BRANCHES:
            p=h[w.key(g,b,k)]
            if p['answer']['score']==max(p['view']['dust']):
                continue
            n+=1
            rows.append(inspect(p,h[w.key(g+1,b,k)]))
    require(n==len(rows),'incomplete omissions')
    return rows


def render():
    out=study(pages.replay(1),1)+study(pages.replay(2),2)
    needed=[r['id'] for r in out if r['needed']]
    helped=[r['id'] for r in out if r['uniform_help']]
    lines=['# 把所有失分都改成满分，会让哪些来访者失去满分','',
           '[提出问题的个案](../fieldnotes/457-someone-used-the-mistake.md) · '
           '[程序](repair.py) · [每一种替换及结果](repair.json)','',
           '看到 28 号之后提出。主实验里 36 个时钟各有四位真实第二代，每位的动作都有人接收。'
           f"144 个选择中有 {len(out)} 份未达最高产量，逐一换成当时所有满分位置，共 {sum(len(r['repairs']) for r in out)} 种替换。"
           '不换接线、不动第三代的物理时钟，第三代的气息也按原句。重新计算那一句的产量和更改后的最高产量。'
           '不推测看到了新题面的人还会不会说出那一句。','',
           '| 第二代 | 实际位置 | 第三代 | 位置 | 原产量 / 最高 | 所有修正会发出的条件 | 仍能或变成满分的修正数 / 总数 |',
           '|---|---:|---|---:|---:|---|---:|']
    def loc(v):
        return v[0] if v else '放弃'
    def who(group):
        return '，包括'+'、'.join(sample_link(i) for i in group) if group else ''
    for r in out:
        old=r['base']
        options='、'.join(map(str,sorted({q['output'] for q in r['repairs']})))
        lines.append(f"| {sample_link(r['id'])} | {loc(r['miss'])} | {sample_link(r['next'])} | "
                     f"{loc(r['held'])} | {old['score']} / {old['high']} | {options} | "
                     f"{r['peaks']} / {len(r['repairs'])} |")
    lines+=['','原来满分，换成前代任何一种满分后都不再满分的前代记录有 '
            f'{len(needed)} 份{who(needed)}。','',
            '反方向，原来没拿到满分，换成前代任何一种满分后都能满分的前代记录有 '
            f'{len(helped)} 份{who(helped)}。','',
            '对照问题只限于“从失分改到满分”。这无法证明某个具体错误是唯一可用的前因。'
            '例如 28 号 S 还有其他失分位置也能送出 1。题面直接给出最高产位置，新来者可能适应新题面。'
            '若允许它重新决策，不能从表里推断它会损失多少。']
    return {'repair.json':dump(out)+'\n','REPAIR.md':'\n'.join(lines)+'\n'}
