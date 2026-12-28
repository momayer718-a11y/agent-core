"""The two-step pattern was nominated after observing clock 13, before clocks 19–36."""
from . import pages,world as w,metrics as m,reference as ref,report,circuits
from .surface import show,dump,require


def one(h,b,g):
    r=h[w.key(g,b,'B')]
    before=m.event(r,'S')
    e=before['result']
    other=h[w.key(g,b,w.ROLES[e])]
    after=m.event(other,'S')
    ok=before['novel'] and e not in (0,1) and after['best'] and after['result']==1
    panels_differ=show(r['view'])!=show(other['view'])
    both=ref.agreement(r)['first'] and ref.agreement(other)['first']
    path=circuits.stitch(b,'S',g,h)
    ring=next((q for q in path['cycles'] if 1 in q),None)
    require(not ok or ring==(1,e),'cycle mismatch')
    return dict(seed=b,source=r['case']['id'],new=before['novel'],out=e,second=other['case']['id'],
                second_best=after['best'],back=after['result'],paired=ok,different=panels_differ,
                both_first=both,ring=ring,hit=ok and panels_differ and both)


def compute(a):
    h=pages.replay(a)
    return [one(h,b,4*a) for b in w.seeds(a)]


def note(a):
    allrows=[]
    lines=['# 隔一步回来','',
           '[原问题与提出时点](../fieldnotes/443-every-other-time.md) · [算法](alternate.py) · '
           f'[逐项数据](alternate{a}.json) · [其余回路](loops{a}.md)','',
           '只用 S 的重算。先取条件 1 的独立探针，查看它是否落在新增满分行、是否发出另一非空条件。'
           '再查独立接到这一条件的人是否也满分、是否发出 1。两个画面必须不同，都要选择第一项。'
           '下表展示第一个人选择对应的后果 e，以及第二个人在 e 中作出的决定。'
           'e 恰为 1 时两栏为同一份访问，不能算跨人。条件 1 不在环上时，环一栏标为“无”。','']
    for i in range(1,a+1):
        rows=compute(i)
        allrows+=rows
        hits=[v['seed'] for v in rows if v['hit']]
        lines+=['## '+('探索组' if i==1 else '留出组')+f'　{len(hits)}/18','',
                '满足的时钟为 '+('、'.join(map(str,hits)) if hits else '零个')+'。这个问题在探索组观察后确定，'
                '留出组单独判断。','',
                '| 钟 | 第一次 | 新增行 | 送 e | 第二次 | 送回 | 含 1 的环 | 两次首项 | 全部满足 |',
                '|---|---|---|---:|---|---:|---|---|---|']
        for v in rows:
            ring=report.ring(v['ring']) if v['ring'] else '无'
            lines.append('| '+' | '.join([str(v['seed']),report.sample_link(v['source']),
                report.checkmark(v['new']),str(v['out']),report.sample_link(v['second']),
                str(v['back']),ring,report.checkmark(v['both_first']),report.checkmark(v['hit'])])+' |')
        lines+=['']
    lines+=['以上只说明相应条件与行为能拼出这条路。未安排真实收件人，也不能从这张表推出一圈已经发生过。']
    return {f'alternate{a}.md':'\n'.join(lines)+'\n',f'alternate{a}.json':dump(allrows)+'\n'}
