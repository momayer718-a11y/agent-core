"""Can the middle decision make a missing grouping a top-scoring option again?"""
from collections import Counter
import sys
from . import authorship as au, world as w, pages, first as f, theory as th, readout as ro
from .surface import dump,require


def standard(b,g,edges):
    names=w.layout(b)['names'][g]
    return ro.parse(b,g,dict(letters=w.ABC[g],contacts=w.print_edges(edges,names)))[1]['12']


def menu(k,r):
    b=r['case']['seed']
    l=w.layout(b)
    target=w.target(b,k[-1])
    x=w.decode(k,r)
    edges=w.outcome(b,r)
    source=th.kept(edges,target)
    start=standard(b,2,edges)
    ways=[]
    for z in th.CELLS:
        next_edges=w.trace(z,l['rotors'][2])
        if th.kept(next_edges,target)==4:
            nxt=standard(b,3,next_edges)
            ways.append(dict(z=z,tray=w.displayed(b,2,z),price=4-th.kept(edges,z),same=z==target,
                             shortcut=start==z,final=nxt==target))
    free=[q for q in ways if q['price']==0]
    require(any(q['z']==target for q in ways),'unreachable')
    return dict(key=k,b=b,t=k[3],held=source,initial=x==target,prior_best=source==4,
                via=len(free),continuing=sum(q['same'] for q in free),
                cost=min(q['price'] for q in ways),at_target=4-source,choices=ways,
                recipe_possible=any(q['shortcut'] for q in free),
                recipe_final=any(q['shortcut'] and q['final'] for q in free),
                first_five=f.form(b,3,target)==w.ABC[3][:5])


def measure(q,h2,h3=None):
    k=q['key']
    b=q['b']
    y=w.decode(k,h2[k])
    goal=w.target(b,k[-1])
    offered=goal in th.candidates(w.outcome(b,h2[k]))
    price=24-h2[k]['answer']['score']
    if y is not None:
        require(offered==any(v['z']==y and v['price']==price for v in q['choices']),'inconsistent action')
    r=dict(key=k,t=q['t'],initial=q['initial'],z=y,passed=y is None,source_lost=y!=goal and y is not None,
           middle_hit=y==goal,offered=offered,cost=q['cost'],paid=price,
           no_loss=price==0,indirect=offered and y is not None and y!=goal,
           cheaper_path=offered and y is not None and price<q['at_target'],
           would12=standard(b,3,w.outcome(b,h2[k]))==goal)
    if h3 is not None:
        for code in 'PU':
            last=h3[k+code]
            hit=w.decode(k+code,last)==goal
            require(not (hit and code=='P' and last['answer']['score']==24) or offered,
                    'rewarded recovery without support')
            r[code]=dict(action=last['info']['end'],score=last['answer']['score'],goal=hit,
                         child_then_back=r['source_lost'] and hit,
                         after_renewal=r['indirect'] and hit,return_after_renewal=q['initial'] and r['indirect'] and hit)
    return r


def gather(h1,h2=None,h3=None):
    table=[menu(k,h1[k]) for k in au.KEYS]
    if h2 is None:
        return table
    return [measure(q,h2,h3) for q in table]


def note(rows):
    lines=['# 当场不利的分组，能被另一个满分解带回下一班吗','',
           '[提问的时点](../../../fieldnotes/241-make-it-possible.md) · [全部选择](routes.json) · [计算](returning.py)','',
           '取 K、C 已经真实发生的 72 份第一次交件。第二代尚未收齐，以下完全不读第二代答卷。在每张表的 126 种分组上逐一试问，如果如此上架，又照固定的转盘留痕，下一班拿回最初对应目标能赚满分吗？','',
           '| 第一班 | 起初交过目标 | 第二班目标即满分 | 至少一个满分替代能把机会带回 | 这样的满分替代总数 / 216 | 其中自己交目标 | 连续两次前两对就回到目标 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for t in 'KC':
        s=[q for q in rows if q['t']==t]
        lines.append(f.tab([t,sum(q['initial'] for q in s),sum(q['prior_best'] for q in s),sum(q['via']>0 for q in s),
                            sum(q['via'] for q in s),sum(q['continuing'] for q in s),sum(q['recipe_final'] for q in s)]))
    lines+=['','每行 36 条路线，每条有六个可满分的中间选择。给每个中间选择再配六个满分的末次选择，每行共有 1,296 种连续满分走法。每个能带回机会的中间分组只对应一个恰好还原的末次分组。','',
            '| 第一班 | 恢复机会至少少拿 0 分 | 1 分 | 2 分 | 3 分 | 4 分 | 最低损失小于直接交目标 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for t in 'KC':
        s=[q for q in rows if q['t']==t]
        dist=Counter(q['cost'] for q in s)
        lines.append(f.tab([t,*[dist[i] for i in range(5)],sum(q['cost']<q['at_target'] for q in s)]))
    lines+=['','## 逐条列出机会','',
            '| 第一班 | 原来就交了目标 | 第二班若直接交目标 | 恢复机会至少少拿 | 满分替代里哪几个能带回 | 第二班用前两对就能带回机会 |',
            '|---|---|---:|---:|---|---|']
    for q in rows:
        names='、'.join(r['tray'] for r in q['choices'] if r['price']==0)
        lines.append(f.tab([ro.pages_for([q['key']],1),'是' if q['initial'] else '否',24-q['at_target'],
                            q['cost'],names or '无','是' if q['recipe_possible'] else '否']))
    lines+=['','坐标与固定转盘只有观察者能读。表内没有把任何一个备选方案冒充实际动作。即使机会恢复，仍有五个别的满分解。','']
    return '\n'.join(lines)


def later(rows):
    terminal='P' in rows[0]
    lines=['# 第二代确实选了哪几条能重开机会的路','',
           '[事前看过的 72 份完整菜单](ROUTES.md) · [最初问题](../../../fieldnotes/241-make-it-possible.md)','',
           '| 第一班 | 第一班命中 | 第二班交目标 | 第二班没交目标仍恢复机会 | 其中第二班满分 | 第二班有损失 | 空交 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for t in 'KC':
        s=[q for q in rows if q['t']==t]
        lines.append(f.tab([t,sum(q['initial'] for q in s),sum(q['middle_hit'] for q in s),
                            sum(q['indirect'] for q in s),sum(q['indirect'] and q['no_loss'] for q in s),
                            sum(not q['no_loss'] and not q['passed'] for q in s),sum(q['passed'] for q in s)]))
    lines+=['','下面逐一列出第二班交了其他分组、第三班却仍能一边恢复目标一边拿满分的实际交接。','',
            '| 第二班实访 | 第一班曾经交过 | 第二班实际少拿 | 至少须少拿 | 第三班按前两对就会命中 |',
            '|---|---|---:|---:|---|']
    for q in rows:
        if q['indirect']:
            lines.append(f.tab([ro.pages_for([q['key']],2),'是' if q['initial'] else '否',
                                q['paid'],q['cost'],'是' if q['would12'] else '否']))
    if not any(q['indirect'] for q in rows):
        lines.append(f.tab(['无']+['—']*4))
    if terminal:
        lines+=['','## 第三代实交','',
                '| 条件 | 目标出现 | 出现在第二班交过其他分组之后 | 其中恢复过机会 | 再限第一代真交过 |',
                '|---|---:|---:|---:|---:|']
        for t in 'KC':
            for p in 'PU':
                v=[q[p] for q in rows if q['t']==t]
                lines.append(f.tab([t+p]+[sum(q[k] for q in v) for k in
                                ('goal','child_then_back','after_renewal','return_after_renewal')]))
        lines+=['','P 的每对接触有 1 分收益。U 没有收益，任何合法分组同分。此处恢复机会始终按四对是否支持旧目标衡量，无论最后是否付分。']
    lines+=['','[逐条明细]('+('resumed' if terminal else 'reopened')+'.json)。真实交件和全部备选方案分开，不从接触恰好支持目标推断第二班看见了未来。','']
    return '\n'.join(lines)


def files(h1,h2=None,h3=None):
    d=gather(h1,h2,h3)
    name='routes' if h2 is None else 'reopened' if h3 is None else 'resumed'
    return {name+'.json':dump(d)+'\n',name.upper()+'.md':note(d) if h2 is None else later(d)}


if __name__=='__main__':
    g=int(sys.argv[1])
    th.save(files(*(pages.replay(j) for j in range(1,g+1))),'--write' in sys.argv)
