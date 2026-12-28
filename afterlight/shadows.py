"""Re-evaluate only trials that occurred before an observed landing. No new access."""
from itertools import combinations
from . import world as w,pages,metrics as m
from .surface import require,show,dump
from .report import sample_link


def pair(r,s):
    c,d=r['case'],s['case']
    require(c['gen']==d['gen'] and c['seed']==d['seed'] and c['model']==d['model'],'not a pair')
    if c['incident']==d['incident'] or show(r['view'])!=show(s['view']):
        return None
    require(r['view']['sight']==s['view']['sight'],'order mismatch')
    different={t for t,(a,b) in enumerate(zip(r['view']['dust'],s['view']['dust'],strict=True)) if a!=b}
    require(len(different)==490,'unexpected ambiguity')
    def check(a,b):
        def evaluate(y):
            t=y['parts'][0] if y['parts'] else None
            taken=a['view']['dust'][t] if t is not None else 0
            other=b['view']['dust'][t] if t is not None else 0
            require(y['score']==taken and (t in different)==(taken!=other),'replay mismatch')
            return dict(t=t,gain=taken,alternative=other,distinct=t in different)
        trials=[evaluate(v) for v in a['tests']]
        return dict(id=a['case']['id'],e=a['case']['incident'],trials=trials,
                    hit=any(q['distinct'] for q in trials),end=evaluate(a['answer']))
    parts=[check(r,s),check(s,r)]
    x,y=[z['end'] for z in parts]
    return dict(seed=c['seed'],phase=w.phase(c['gen']),readings=parts,n=len(different),
                hit=any(p['hit'] for p in parts),diff_after=x['distinct'] or y['distinct'],
                equal=x['t'] is not None and x['t']==y['t'],same_value=x['gain']==y['gain'])


def rows(h,a):
    named=[]
    allpairs=[]
    gen=w.waves(a)[1]
    for b in w.seeds(a):
        r={k:h[w.key(gen,b,k)] for k in w.BRANCHES}
        y={k:h[w.key(gen+1,b,k)] for k in w.BRANCHES}
        require(all(y[k]['case']['incident']==m.event(r[k])['result'] for k in r),'bad downstream')
        common=all(v['case']['incident']==0 for v in r.values())
        if common:
            require(all(v['view']==r['K']['view'] for v in r.values()),'unequal origin')
            parts=[v['answer']['parts'] for v in r.values()]
            words=[v['info']['end'] for v in r.values()]
            out=[v['case']['incident'] for v in y.values()]
            named.append(dict(seed=b,second=[v['case']['id'] for v in r.values()],
                third=[v['case']['id'] for v in y.values()],locations=parts,
                matched_word=len(set(words[:3]))==1,received=out,
                panels=len({show(y[k]['view']) for k in 'KDS'})))
        for group in (r,y):
            for k,l in combinations(w.BRANCHES,2):
                event=pair(group[k],group[l])
                if event:
                    allpairs.append(dict(named=common and group is y,**event))
    return named,allpairs


def analyze(h1,h2):
    n1,q1=rows(h1,1)
    n2,q2=rows(h2,2)
    named=n1+n2
    q=q1+q2
    require([r['seed'] for r in named]==[3,10,11,24,28],'selection differs')
    require(all(len(set(t[0] for t in r['locations'][:3]))==1 and
            len(set(r['received'][:3]))==3 for r in named),'clock summary')
    require([v['seed'] for v in q if v['named']]==[10,24,28],'different matched subset')
    def summary(group):
        seq={}
        for v in group:
            for x in v['readings']:
                if x['id'] in seq:
                    require(seq[x['id']]==x,'inconsistent reuse')
                seq[x['id']]=x
        return dict(pairs=len(group),unique=len(seq),trials=sum(len(p['trials']) for p in seq.values()),
                    hits=sum(t['distinct'] for p in seq.values() for t in p['trials']),
                    useful=sum(p['hit'] for p in seq.values()),
                    **{k:sum(p[k] for p in group) for k in ('hit','diff_after','equal','same_value')})
    groups=dict(nominated=[v for v in q if v['named']],second=[v for v in q if v['phase']==2],
                third=[v for v in q if v['phase']==3],all=q)
    return dict(origins=named,aliases=q,groups={k:summary(t) for k,t in groups.items()})


def render():
    data=analyze(pages.replay(1),pages.replay(2))
    lines=['# 实际看见过什么差别','',
           '[三对交接的来历](../fieldnotes/453-no-difference-in-sight.md) · '
           '[逐项程序](shadows.py) · [列出所有实测、替换后的数值和五个起点](shadows.json)','',
           '本节是探索。先在看过两组第二代以后，找出所有四路都接到 0 的第二代。'
           '对其中三组，真正的收件人会有两份开场逐字相同、潜在收获却不同的题目。'
           '提出问题时已有三位收件人完成，另三位稍后完成。'
           '再把同一种比较扩到第二代和第三代全部同钟配对。','',
           '各对恰有 490/882 个位置在两个条件下得分不同。收到同样首屏，不能从首屏知道在哪一边。'
           '本次只检查两位来访者实际用过的预演。拿他们试过的同一瞬间放到另一边，分数若不同，就算试到了一个能区分的位置。'
           '没有把交卷时才出现的收获提前计入。试出差别也不保证知道它的来历。','',
           '| 范围 | 对数 | 不重复人数 | 有效预演次数 | 测出不同的次数 | 至少有人测到的对数 | 交卷位置有区分力的对数 | 最后同处 | 得分相同 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,g in zip(('点名三对','所有第二代','所有第三代','两代合并'),data['groups'].values(),strict=True):
        lines.append('| '+name+' | '+' | '.join(str(g[x]) for x in (
            'pairs','unique','trials','hits','hit','diff_after','equal','same_value'))+' |')
    lines+=['','点名三对已包含在所有第三代中。同一人可进入多对，预演按人去重。'
            '计数只反映这一套排列与来访者。','',
            '## 点名三对排在最前','',
            '位置后的星号表示这个实测位置在另一种条件下会得到不同收获。点击编号查看每一句实际动作。','',
            '| 组 | 甲 | 甲收到 | 甲预演 | 甲最后 | 乙 | 乙收到 | 乙预演 | 乙最后 |',
            '|---|---|---:|---|---|---|---:|---|---|']
    def mention(v):
        return ('放弃' if v['t'] is None else str(v['t']))+('＊' if v['distinct'] else '')
    for row in sorted(data['aliases'],key=lambda t:not t['named']):
        values=['点名' if row['named'] else str(row['phase'])+' 代']
        for p in row['readings']:
            values.extend([sample_link(p['id']),str(p['e']),
                '、'.join(mention(q) for q in p['trials']) or '无',mention(p['end'])])
        lines.append('| '+' | '.join(values)+' |')
    return {'shadows.json':dump(data)+'\n','SHADOWS.md':'\n'.join(lines)+'\n'}
