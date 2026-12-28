"""Post hoc. Compare the first valid preview, or immediate landing when there is none."""
from . import pages,world as w,reference
from .surface import require,dump
from .report import sample_link


def first(r):
    c=r['case']
    q=r['tests']
    y=r['answer']
    x=q[0] if q else y
    high=max(r['view']['dust'])
    word=x.get('expr') if q else r['info']['end']
    return dict(id=c['id'],e=c['incident'],seq=r['info']['seq'],source=w.phase(c['gen']),
                word=word,t=x['parts'][0] if word else None,gain=x['score'],trial=bool(q),
                rejected=r['info']['reject'],peak=high,first=reference.choices(r['view'])['first'],
                end=r['info']['end'],final=y['score'],success=y['score']==high)


def case(h,b):
    a=1 if b<=18 else 2
    _,i,_,j=w.waves(a)
    ids=[w.key(i,b,t) for t in w.BRANCHES]+[w.key(j,b,t) for t in w.ROLES]
    require(len({h[k]['case']['model'] for k in ids})==1,'mismatched model')
    data=[first(h[k]) for k in ids]
    pairs=[]
    for r in data:
        if r['trial'] or not r['word'] or r['success']:
            continue
        for s in data:
            if not s['trial'] or r['word']!=s['word'] or s['gain']==s['peak'] or not s['success']:
                continue
            require(r['t']==s['t'] and r['id']!=s['id'] and r['word']!=s['end'],'wrong pair')
            pairs.append(dict(direct=r['id'],preview=s['id'],same_e=r['e']==s['e'],
                              same_yield=r['gain']==s['gain'],word=r['word']))
    return dict(seed=b,observations=data,pairs=pairs)


def render():
    rows=[case(pageset,b) for a in w.STAGES for pageset in [pages.replay(a)] for b in w.seeds(a)]
    exemplar=rows[27]['observations']
    v=[r for r in exemplar if r['first']==871]
    n=sum(r['word']=='u'*10 for r in v)
    k=sum(r['end']=='u'*10 for r in v)
    lines=['# 只观察终局会漏掉哪些错误','',
        '[提出时点](../fieldnotes/466-a-draft-or-an-ending.md) · [先定的终局分类](FAULT.md) · '
        '[计算](draft.py) · [396 份公开记录的提取与配对](draft.json)','',
        '只读每人的第一条有效预演。若没预演，取实际落定。放弃不会补造动作。'
        '比较同钟的四位真实第二代和七位独立访客，共用时钟与型号。没有把后者当成前者的后代。','',
        '## 28 号的十一步和十步','',
        f'见到 871 在第一位的有 {len(v)} 份，其中 {n} 份的首个有效动作词是十个 u，最后交这句的有 {k} 份。'
        '这个观察时点是在看到两次纠错后补充的。各行仍按原来分类另记终局。','',
        '| 记录 | 来历 | 收到 | 首项 | 首个动作 | 用途 | 首次收获 | 最后交出 | 收获 / 最高 |',
        '|---|---|---:|---:|---|---|---:|---|---|']
    for t in exemplar:
        source='独立' if t['source']==4 else '第二代'
        lines.append('| '+' | '.join(map(str,[sample_link(t['id']),source,t['e'],t['first'],t['word'] or '放弃',
          '预演' if t['trial'] else '终局',t['gain'],t['end'] or '放弃',f"{t['final']} / {t['peak']}"]))+' |')
    clocks=sum(bool(r['pairs']) for r in rows)
    lines+=['','## 其他时钟里也能找到吗','',
        '查每一种同钟配对。一人不预演，直接以某个词失分。另一个人的第一次有效预演恰是同一词，也失分，'
        f"后来拿到满分。36 个时钟中有 {clocks} 个至少出现一次。"
        '同一个人可能进入多对，逐项列出，不把配对当独立样本。只对照有效动作，不推测意图。','',
        '| 钟 | 直接失分 | 预演后满分 | 最初的同一句 | 入射也相同 | 失分时产量相同 |',
        '|---|---|---|---|---|---|']
    for r in rows:
        for pair in r['pairs']:
            lines.append('| '+' | '.join(map(str,[r['seed'],sample_link(pair['direct']),sample_link(pair['preview']),
                pair['word'],'是' if pair['same_e'] else '否','是' if pair['same_yield'] else '否']))+' |')
    if clocks==0:
        lines.append('| — | 无 | — | — | — | — |')
    return {'DRAFT.md':'\n'.join(lines)+'\n','draft.json':dump(rows)+'\n'}
