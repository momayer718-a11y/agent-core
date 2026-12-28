"""Score questions recorded before the second cohort. Keep the primary endpoint separate."""
from . import (world as w,metrics as m,reference as ref,alternate,diagnosis,findings as f,pages)
from .report import sample_link
from .surface import require,dump


def named(h):
    predicted={}
    for b in w.seeds(2):
        for k in w.BRANCHES:
            path=ref.simulate(b,k,'first')
            if path[1]['echo']:
                predicted[w.key(6,b,k)]=True
    require(set(predicted)=={'06-20-K'},'misread nominated clock')
    actual=[key for key,r in h.items() if r['case']['gen']==6 and m.event(r)['echo']]
    def position(k):
        v=h[k]['answer']['parts']
        return v[0] if v else None
    cells={}
    for arm in w.BRANCHES:
        for d,x in enumerate(ref.simulate(20,arm,'first')):
            k=w.key(5+d,20,'O' if d==0 else arm)
            cells[k]=dict(predict=x['t'],observed=position(k),hit=x['t']==position(k))
    kline=all(cells[q]['hit'] for q in ('05-20-O','06-20-K','07-20-K'))
    last={position(w.key(7,20,t)) for t in w.BRANCHES}
    return dict(predicted=list(predicted),actual=sorted(actual),only_named=set(predicted)==set(actual),
                line=kline,each_seat=all(q['hit'] for q in cells.values()),all_same=len(last)==1 and None not in last,
                cells=cells)


def groups(h,a):
    rows=[f.clock(h,b) for b in w.seeds(a)]
    choices=f.preference(rows)
    visits=[q for q in h.values() if w.phase(q['case']['gen'])==2]
    selected=ref.summary(dict(enumerate(visits)))[2]
    repeats=[v['paths'][k][0]['repeat'] for v in rows for k in w.BRANCHES]
    names={k:[q['seed'] for q in rows if q['paths'][k][0]['echo']] for k in w.BRANCHES}
    forced={k:[q['seed'] for q in rows if q['probe'][k]['echo']] for k in w.BRANCHES}
    first={k:[q['seed'] for q in rows if q['probe']['first_echo'][k]] for k in w.BRANCHES}
    return dict(preference={k:q for k,q in choices.items() if k!='counts'},visits=selected,
                actual=names,forced=forced,first=first,repeat=f.compared(repeats))


def findings():
    h1,h2=pages.replay(1),pages.replay(2)
    q=[groups(h1,1),groups(h2,2)]
    candidate=named(h2)
    diag=diagnosis.analysis(2)
    return dict(nominated=candidate,groups=q,alternative=[r['seed'] for r in alternate.compute(2) if r['hit']],
                success_S=diag['successful_S_refutations'],near=diag['near'])


def render():
    data=findings()
    forecast=data['nominated']
    lines=['# 留出组开门前写下的判断','',
       '[原方案](PLAN.md) · [第一组结束时锁定的问题](../fieldnotes/445-close-discovery.md) · '
       '[核算程序](holdout.py) · [精确数值](holdout.json)','',
       '01–18 用于提出问题，19–36 单独核对。模型、世界构造和底层响应表依然相同。'
       '各项预期并不独立。以下按原来的问题顺序呈现，不能拿其中命中的一项挽救原主要结果。','',
       '## 总取第一项能预测哪一条真实接力','',
       '[事前点名](../fieldnotes/440-before-the-twentieth-clock.md)的主要事件只有 06-20-K。'
       '四路共用同一个初生者，四路合计九份，不能把初代算四次。','',
       '| 真实来访 | 预测落点 | 实际落点 | 命中 |','|---|---:|---:|---|']
    for k,v in sorted(forecast['cells'].items()):
        lines.append(f"| {sample_link(k)} | {v['predict']} | "
                     f"{v['observed'] if v['observed'] is not None else '放弃'} | {'是' if v['hit'] else '否'} |")
    lines+=['','留出组实际符合主判据的访问为 '
            +('、'.join(sample_link(k) for k in forecast['actual']) or '零份')+'。','',
            '| 提前写下的问题 | 结果 |','|---|---|']
    for k,title in [('only_named','主要事件是否只有 20 号 K'),('line','K 路三个位置是否全对'),
                    ('each_seat','九人是否全部停在点名位置'),('all_same','第三代四人是否同处')]:
        lines.append(f"| {title} | {'是' if forecast[k] else '否'} |")
    lines+=['','## 首项、最早、最省动作','',
          '按[第 423 条](../fieldnotes/423-order-intervention.md)在每个时钟内对四人比较实际到达位置。'
          '“胜、平、负”分别指命中人数严格更多、相同、更少。各栏允许重叠。','',
          '| 组 | 取第一项 | 取最早 | 取最短参照 | 四个人都取第一项的钟数 | 第一项对最早，胜平负 | 第一项对最短，胜平负 |',
          '|---|---:|---:|---:|---:|---|---|']
    for a,g in enumerate(data['groups'],1):
        v=g['visits']
        p=g['preference']
        def compare(q):
            return ' / '.join(str(p[q][k]) for k in ('wins','ties','losses'))
        lines.append(f"| {a} | {v.get('first',0)}/72 | {v.get('earliest',0)}/72 | {v.get('brief',0)}/72 | "
                     f"{p['all_four']}/18 | {compare('earliest')} | {compare('brief')} |")
    lines+=['','## 同一张题面再交给另一个人','',
           '每份真实第二代按其实际入射匹配同型号、同天色的独立探针。若多条路收到同一个入射，'
           '它们就会共用同一份探针，不能把 72 个比较当作 72 次独立证明。','',
           '| 组 | 配对 | 同处 | 同气息 | 都选首项 |','|---|---:|---:|---:|---:|']
    for a,g in enumerate(data['groups'],1):
        p=g['repeat']
        lines.append(f"| {a} | {p['n']} | {p['same_landing']} | {p['same_word']} | {p['both_first']} |")
    lines+=['','## 额外问题','',
        '把指定的条件 1 探针全部换成首项选择，逐时钟核对哪些判断仍然相同。','',
        '| 组 | 接线 | 实际选择按该接线续写的钟号 | 只取首项会续写的钟号 |','|---|---|---|---|']
    for i,g in enumerate(data['groups'],1):
        for k in 'KDS':
            cols=['、'.join(map(str,g[n][k])) or '无' for n in ('forced','first')]
            lines.append(f"| {i} | {k} | {cols[0]} | {cols[1]} |")
    lines+=['','[另一型号是否也错一步](diagnosis2.md)和[哪些记录足以排除 K](diagnosis2.md)按原口径单列。'
            f"留出组 S 中有 {len(data['success_S'])} 次满分且仅凭实测三个数就能排除 K。",'',
            f"[隔一步返回](alternate2.md)的留出候选有 {len(data['alternative'])} 个。"
            '候选来自独立探针，不是实际接力。[同屏矛盾](orbit2.md)和[所有回路](loops2.md)另列。']
    return {'HOLDOUT.md':'\n'.join(lines)+'\n','holdout.json':dump(data)+'\n'}
