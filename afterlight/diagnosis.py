"""After-the-fact identity tests with two different observation budgets."""
from . import screens,world as w,metrics as m,pages,equivalence as eq,reference
from .surface import require,dump
from .report import sample_link


def analysis(a):
    h=pages.replay(a)
    rows=screens.replay(a)
    for k,r in rows.items():
        x=h[k]
        c=x['case']
        y=h[w.key(c['gen']+1,c['seed'],c['task'])]
        e=m.event(x)
        require(r==dict(received=e['expanded'],used=e['novel'],
                        child=y['case']['incident']==1,complete=e['echo']),'screen disagreement')
    departures=eq.departures(h)
    matches=[v for v in departures['conflicts'] if v['arm']=='S' and
             v['triple_alone'] and v['value']==max(h[v['id']]['view']['dust'])]
    failures=[v for v in departures['conflicts'] if v['arm']=='D']
    require(all(v['value']<max(h[v['id']]['view']['dust']) for v in failures),'matched failure')
    selected=(['03-02-K','03-02-B','03-02-D','03-02-S'] if a==1 else ['08-31-E','08-31-F'])
    near=[]
    for k in selected:
        r=h[k]
        end=r['info']['end']
        parts=r['answer']['parts']
        near.append(dict(id=k,first=reference.choices(r['view'])['first'],breath=end,
                         t=parts[0] if parts else None,score=r['answer']['score']))
    return dict(raw_screens=rows,summary=screens.summary(rows),witnesses=departures,
                successful_S_refutations=[v['id'] for v in matches],near=near)


def report(n):
    labels=['探索 01–18','留出 19–36']
    intro=['# 看得到什么，决定可以辨认什么','',
           '[原定的可见机会](PLAN.md) · [两个匿名世界的等价构造](ANONYMITY.md) · '
           '[只看画面](screens.py) · [逐项比较](diagnosis.py)','',
           '## 先拿掉行、列、后果和输入的名字','',
           '从七个独立开场画面取最高产时刻集合的并集。找出覆盖全部位置的唯一画面，'
           '再找出同样产量而位置更少的唯一画面。若没有唯一解，拒绝作答。'
           '两者的差集给出新增机会。对实际第二代检查它是否看到前一种画面、是否落在新增位置。'
           '再检查真实接收者的最高选项个数和最高产量是否又符合该形状。','',
           '这个步骤只读题面上的最高产量与位置、实际落点和产量，'
           '需要知道哪些画面共用时钟以及谁接谁的班。它是在看到探索组后写出的程序，'
           '不能当作未接触过问题的人自发提出的判据。','',
           '| 组 | 路 | 对照份数 | 看到了 | 用了 | 后代看到（含重新出现） | 三项都中 | 与带标签记录不符 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    later=['','## 有哪些实际动作能排除原关系','',
           '一是只给入射、实际产量、实际送达的条件。二是允许主持人再计算其他六种入射下的产量。'
           '在不知道隐藏地址的前提下，问有没有一个 K 动作能解释全部读数。'
           '每份单独查，不能由此推断多份一定有同一个全局解释。','',
           '| 组 | 路 | 有落点 | 三个数足以排除 | 七次干预后可排除 |','|---|---|---:|---:|---:|']
    miss=['','## 880 旁边的一步','',
          '[第 430 条的事先问题](../fieldnotes/430-one-instant-away.md)是另外的时钟和型号会不会也只用 u 停在 881。'
          '同组共享时钟，不能当作两次独立重复。','',
          '| 记录 | 首项 | 气息 | 实际到达 | 产量 |','|---|---:|---|---:|---:|']
    outcomes=[]
    raw=[]
    for a in range(1,n+1):
        v=analysis(a)
        raw.append(v)
        label=labels[a-1]
        w0=v['witnesses']
        for branch in w.BRANCHES:
            r=v['summary'][branch]
            intro.append('| '+' | '.join(map(str,[label,branch,r['n'],r['received'],r['used'],
                                                  r['child'],r['complete'],0]))+' |')
            later.append('| '+' | '.join(map(str,[label,branch,w0['counts'].get(branch,0),
                     w0['triplet'].get(branch,0),w0['marginal'].get(branch,0)]))+' |')
        ids=v['successful_S_refutations']
        outcomes.append(label+'，S 中取得满分而三个数仍排除 K 的来访有 '+str(len(ids))+' 份。'+
                        '、'.join(map(sample_link,ids)))
        for r in v['near']:
            miss.append(f"| {sample_link(r['id'])} | {r['first']} | {r['breath'] or '放弃'} | "
                        f"{r['t'] if r['t'] is not None else '—'} | {r['score']} |")
    text=intro+later+['','[探索后固定的留出问题](../fieldnotes/435-a-failure-can-witness.md)是 S 中能否再见到至少一次这样的满分交接。','']
    for value in outcomes:
        text.extend([value,''])
    text+=miss+['',f'[逐份复算结果](diagnosis{n}.json)']
    return {f'diagnosis{n}.md':'\n'.join(text)+'\n',f'diagnosis{n}.json':dump(raw)+'\n'}
