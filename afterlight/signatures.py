"""Observation after initial choices. Compare full local response classes, not sources."""
from collections import Counter
from . import pages,metrics,world as w,recognition
from .prism import pages as pp
from .relay import world as rw,pages as rp
from .surface import dump,require


def tabulate():
    worlds=pages.replay(1)|pages.replay(2)
    extra=rp.replay(1)
    rotation=pp.replay(1)
    seen=[]
    def record(bucket,r,wire,action,receivers,live):
        c=r['case']
        d=metrics.row(c['seed'],c['incident'],action,wire)
        for child in receivers:
            require(d['result']==child['case']['incident'],'no such receiver')
        require(bool(receivers)==live,'incorrect status')
        if not d['echo']:
            return
        j,color=action
        sig=recognition.spectrum(action)
        identical=[a for a in w.ACTIONS if recognition.spectrum(a)==sig]
        require(len(identical)==3 and {a[0] for a in identical}=={j} and j in (122,123),
                'other explanation for a local profile')
        require(tuple(w.dose(action,e) for e in w.STATES)==sig and
                r['answer']['score']==sig[c['incident']],'wrong receipt')
        seen.append(dict(id=c['id'],wire=wire,bucket=bucket,t=r['answer']['parts'][0],row=j,c=color,
                         series=sig,delivered=[x['case']['id'] for x in receivers]))
    for r in worlds.values():
        c=r['case']
        g,b,k=c['gen'],c['seed'],c['task']
        if w.phase(g)==2:
            record('primary',r,k,w.action(r),[worlds[w.key(g+1,b,k)]],True)
        if w.phase(g)==4 and c['incident']==1:
            for a in 'KDSB':
                record('probe',r,a,w.action(r),[],False)
    for r in extra.values():
        c=r['case']
        g,b,k=c['gen'],c['seed'],c['task']
        if g==1:
            for arm in ('KP','DQ'):
                record('root',r,arm[0],rw.action(r),[extra[rw.key(2,b,x)] for x in arm],True)
        elif g==2:
            record('relay',r,rw.PHYSICS[k],rw.action(r),[extra[rw.key(3,b,k)]],True)
    for r in rotation.values():
        for a in 'KD':
            record('rotate',r,a,w.action(r),[],False)
    names=('primary','root','relay','probe','rotate')
    counts={k:dict(Counter(str(r['row']) for r in seen if r['bucket']==k)) for k in names}
    valid=recognition.observed()['valid']
    four=['06-20-K','02-60-K','02-63-D','02-66-D']
    group={r['id']:r for r in seen if r['id'] in four}
    require(set(group)==set(four) and len({group[k]['series'] for k in group})==1,'named landings')
    translations=[]
    for r in valid:
        by={v:k for k,v in r['homes'].items()}
        translations.append([by[group[k]['row']] for k in four])
    return dict(landings=sorted(seen,key=lambda r:(names.index(r['bucket']),r['id'],r['wire'])),
                counts=counts,cohort=four,common=translations)


def render():
    data=tabulate()
    names={'primary':'主实验第二代','root':'接力初代','relay':'接力第二代',
           'probe':'独立给 1','rotate':'三项换序'}
    source={'primary':'144 人','root':'18 人，K 和 D 各算一次','relay':'72 人',
            'probe':'36 人，四种接法重算','rotate':'54 人，K 和 D 分别重算'}
    lines=['# 认出它们彼此相同，能否说出原来的名字','',
           '[提出时间](../fieldnotes/487-together-without-a-name.md) · [计算](signatures.py) · '
           '[可复核的明细](signatures.json) · [四张翻译表](RECOGNITION.md)','',
           '逐一核对所有有后人的选择。按当时的接法，收到条件 1、用满分新增位置、再发 1，且有接收者。'
           '主实验初代只有均一产量，无法收到 1。各组第三代无接收者。另列独立施加和换序试验的假想后果。'
           '每个时钟都沿用同一套列编号。同一位初代可以分成两条传递路径。','',
           '| 范围 | 检查过哪些选择 | 第 122 行 | 第 123 行 | 有人收到 |',
           '|---|---|---:|---:|---|']
    for k,z in data['counts'].items():
        live=k in ('primary','root','relay')
        lines.append(f"| {names[k]} | {source[k]} | {z.get('122',0)} | {z.get('123',0)} | {'是' if live else '否'} |")
    lines+=['','表中有共同前人、同一时钟、刻意换位和一人重算多种接法，不能相加估计发生率。'
           '把每个动作分别放回它自己的时钟，将输入从 0 换到 6。下面的数值是观察者重算的收获，'
           '当事人实际上每人只拿过一套条件。','']
    for j in (122,123):
        s=recognition.spectrum((j,1))
        cols=[c for a,c in w.ACTIONS if recognition.spectrum((a,c))==s]
        lines.append(f"- {j} 行是 "+'、'.join(map(str,s))+'。原末端作用可能是 '+'、'.join(map(str,cols))+'。')
    lines+=['','**四个第二代的相同之处。** 20 号来自主实验，60、63、66 号来自另有给定开局的三代接力。'
           '这四次的七种收获和实际离开时的作用相同。后两次依靠错排才产生该作用。'
           '它们共用一种新旧翻译时，下面列出四种合法对应下的四个旧名字。','',
           '| 译法 | 20 K | 60 K | 63 D | 66 D |','|---|---|---|---|']
    for i,item in enumerate(data['common'],1):
        lines.append('| '+str(i)+' | '+' | '.join(item)+' |')
    lines+=['','若只有一个共用的译法，换哪种都仍属于同一类。若允许每个时钟各选一种，'
            '就可以在不改变任何实测读数的情况下让它们的旧名字不同。'
            '这里能判断的是当下作用的一致性。不能由此恢复特定经历或整张旧接线。','',
            '## 所有符合三步的记录与两类重算','',
            '| 组 | 动作 | 位置 | 行 | 末端作用 | 用的接法 | 真实接收 |',
            '|---|---|---:|---:|---:|---|---|']
    def item(k):
        b=int(k[3:5])
        folder='first' if b<=18 else 'second' if b<=36 else 'prism/visits' if b<=54 else 'relay/visits'
        return f'[{k}]({folder}/{k}.md)'
    for r in data['landings']:
        fields=[names[r['bucket']],item(r['id']),r['t'],r['row'],r['c'],r['wire'],
                '、'.join(map(item,r['delivered'])) or '无']
        lines.append('| '+' | '.join(map(str,fields))+' |')
    return {'signatures.json':dump(data)+'\n','SIGNATURES.md':'\n'.join(lines)+'\n'}
