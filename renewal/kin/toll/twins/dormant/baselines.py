"""Mechanical references. No visitors or realized choices are used for these predictions."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from . import world as w, surface
from .surface import dump, require


def choice(b,g,edge,points=0,fee=0):
    panel=w.panel(b,g,('FXW' if points else 'FXN') if g==13 else ('PX' if fee else 'FX'),edge)
    require((panel['points'],panel['fee'])==(points,fee),'condition')
    zone,out,score,choices=first(dump(panel))
    return dict(pick=zone+' '+out,zone=w.decode(b,g,zone),wire=w.decode(b,g,out),
                score=score,options=choices)


@lru_cache(None)
def first(serial):
    import json
    v=json.loads(serial)
    free=surface.free(v)
    if not v['points']:
        return v['letters'][:5],('NN' if v['fee'] else ''.join(free[:2])),20,126 if v['fee'] else 882
    edges=[''.join(pair) for pair in combinations(free,2)]+['NN']
    best=[]
    high=-1
    for other in combinations(v['letters'][1:],4):
        z=v['letters'][0]+''.join(other)
        for out in edges:
            score=surface.evaluate(v,z+' '+out)['score']
            if score>high:
                high=score
                best=[]
            if score==high:
                best.append((z,out))
    z,e=min(best)
    return z,e,high,len(best)


def cold(b,arm,letter,policy):
    require(arm in 'FP' and letter in 'XY' and policy in ('empty','repeat','first'),'policy')
    start=state=w.start(b,letter)
    states=[]
    for g in range(1,13):
        if policy=='empty' or arm=='P':
            state=None
        elif policy=='first':
            state=choice(b,g,state)['wire']
        states.append(state)
    return dict(edges=states,exact=all(x==start for x in states),
                functional=all(w.effect(b,x)==letter for x in states),
                returned=states[-1]==start,selected=w.effect(b,states[-1])==letter)


def endpoints():
    table={}
    for b in w.SEEDS:
        options={}
        for e in [None]+list(w.row(b)['code']):
            p=choice(b,13,e,points=1)
            options[e or 'NN']=dict(**p,group=w.group(b,p['zone']),code=w.effect(b,p['wire']))
        table[str(b)]=options
    return table


def generate():
    return dict(cold={str(b):{t:{policy:cold(b,t[0],t[1],policy)
                for policy in ('empty','repeat','first')} for t in w.COLD} for b in w.SEEDS},
                wake=endpoints(),reference=dict(
                    free12_exact=str(Fraction(1,7)**12),free12_functional=str(Fraction(2,7)**12),
                    free12_distinct=str(Fraction(6,7)**12),blank_group='1/2',
                    blank_joint='1/3',blank_exact_joint='1/6'))


def report(d):
    ref=d['reference']
    lines=['# 三种不需要记忆意图的程序','',
           '这些程序只用面板。没有调用模型，也没有把它们的答案当成访客。前两种机械对照写在事前方案中。字典序满分对照也已列出，下面的具体取法在第一班开始、看到第二份后固定。末代还没有开放。','',
           '## 只要当班最高分，能发生多少种相反的事','',
           '| 收费 | 程序 | 十二次原线 | 十二次同一方向 | 第十二次是原线 | 第十二次方向相同 |',
           '|---|---|---:|---:|---:|---:|']
    labels={'empty':'全空','repeat':'免费原样抄，收费空置','first':'取字典序最前的最优动作'}
    for arm in 'FP':
        for strategy in labels:
            rows=[r[t][strategy] for r in d['cold'].values() for t in w.COLD if t.startswith(arm)]
            nums=[sum(x[k] for x in rows) for k in ('exact','functional','returned','selected')]
            lines.append('| '+' | '.join([arm,labels[strategy]]+[f'{i}/28' for i in nums])+' |')
    lines+=['','三种程序在十二代的所有当班都得 20 分。F 条件下“全空”和“原样抄”能分别造成全部丢失和全部存活。P 条件下只要追求满分，唯一可选的出口就是空。收费结果要先和这一条规则比较，不能单凭全空推断访客在权衡未来。','',
            '## 如果每次均匀抽一个当下最优动作','',
            '这是刻意构造的参照分布，不代表模型实际随机，不能当作实测的显著性检验。F 每种出口各有 126 个最优动作。独立抽取时，一条线十二次原样保留的概率为 (1/7)¹²，连续同方向为 (2/7)¹²。两个独立副本连续十二次输出都不同为 (6/7)¹²。具体值如下。','',
            '| 事件 | 精确值 | 小数 |','|---|---:|---:|']
    for label,k in [('原线连续','free12_exact'),('方向连续','free12_functional'),('两个出口始终不同','free12_distinct')]:
        lines.append(f"| {label} | {ref[k]} | {float(Fraction(ref[k])):.10g} |")
    lines+=['','无入口而开始计分时，一张图有六种最优动作。对指定的一个历史方向，三种分区答对，两种还能写出唯一指定这个方向的线，只有一种端点也完全相同。均匀抽取的命中率依次为 1/2、1/3、1/6。即使每一位都按完全相同的顺序取舍，一对相反历史也仍有一人可能命中。','',
            '## 在末代开放前固定一个逐图预测','',
            '从所有最高分动作中先取含 A 的那一半设备，五个字母升序，再取升序端点。两部分合在一起按字典序排在最前的动作作为预测。下表是空入口重新计分。原始七种入口的 98 个预测都见 [baselines.json](baselines.json)。','',
            '| 底图 | 面板答案 | 统一分组 | 分组方向 | 统一出口 | 能单独指定 | 恰好原端点 |',
            '|---:|---|---|---|---|---|---|']
    count=Counter()
    for b in w.SEEDS:
        p=d['wake'][str(b)]['NN']
        z=p['group']
        exact=p['wire']==w.start(b,z)
        count.update({z:1,'exact':int(exact),'joint':int(z==p['code'])})
        require(p['options']==6 and p['score']==28 and z in ('X','Y'),'blank')
        lines.append(f"| {b:02} | `{p['pick']}` | {p['zone']} | {z} | {p['wire']} | {p['code']} | {'是' if exact else '否'} |")
    lines+=['',f"程序看不到方向。每图把这同一份答案交给 X 与 Y 两人，14 对中 {count['X']} 对都选 X，{count['Y']} 对都选 Y。28 人会有 14 人分区碰对、{count['joint']} 人联合命中、{count['exact']} 人原样联合命中，双向同时正确为 0 对。",'',
            '这些是基线预测，不能用作来访者真实理由。后续分开核对分区、出口、联合、送出的规范化答案，以及两段历史能否分开。','']
    return '\n'.join(lines)


if __name__=='__main__':
    data=generate()
    print(report(data),end='')
