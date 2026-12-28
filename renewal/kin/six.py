"""Observer side information only. No change to entrypoints, settlements or input tables."""
import sys

from . import graphs as g, meetings as m, oracle as o, readout as rr
from .surface import dump,require


def stamp(group):
    """Separate every pair confusable after one unknown missed meeting."""
    adjacent={r['kind']:set(r['competitors']) for r in group['rows']}
    tags={}
    while len(tags)<len(adjacent):
        blocked={k:{tags[v] for v in friends if v in tags}
                 for k,friends in adjacent.items() if k not in tags}
        best=max(blocked,key=lambda k:(len(blocked[k]),len(adjacent[k]),k))
        tags[best]=min(set(range(1,len(adjacent)+1))-blocked[best])
    return tags


def check(pool,tags):
    return all(len(set(tags[k] for k in choices))==len(choices) for choices in pool.values())


def witness(kinds,b,r):
    cols=o.details(b,r,'A')
    return {k:[o.ceiling(c,k) for c in cols] for k in kinds}


def result():
    group=m.analyze()
    rows=group['rows']
    triple={v['kind']:g.degree(o.shape(v['kind'])).count(3)%2 for v in rows}
    require(check(group['full'],triple) and any(len(v)>1 for v in group['full'].values()),'bit')
    tags=stamp(group)
    n=max(map(len,group['weak'].values()))
    lower={k:v for k,v in group['weak'].items() if len(v)==n}
    require(n==len(set(tags.values())) and check(group['weak'],tags),'gap in bounds')
    ids={visit:v for v in rows for visit in v['visits']}
    pairs=[]
    for key,a in sorted(ids.items()):
        if not key.endswith('A'):
            continue
        other=key[:-1]+'B'
        b=ids[other]
        if a['kind']==b['kind']:
            continue
        shared=sorted(set(a['erased'])&set(b['erased']))
        for q in shared:
            def options(s):
                return [e for e,rest in zip(s['meets'],s['erased']) if rest==q]
            pairs.append(dict(left=key,right=other,a=a['kind'],b=b['kind'],result=q,
                              lost_a=options(a),lost_b=options(b),
                              best=witness(group['weak'][q],int(key[:2]),int(key[3]))))
    return dict(triple_parity=triple,colors=tags,lower=lower,n=n,pairs=pairs)


def note(z):
    out=['# 恰好还缺几个区别','',
         '[为何要数](../../fieldnotes/166-meeting.md) · [相遇记录与全部候选](meetings.json) · [可复算的标签和反例](six.json) · [算法](six.py)','',
         '固定八站七线、每站最多三线。读者知道这个规则和完整的合法目录，想从七条线互相见过谁还原无名实物。我们事后设计一种补充标记，要求它由原物决定，不能查看将要漏记的位置。问题是确保全部 66 种都没有歧义，最少需要多少种标记。','',
         '## 完整相遇图外，最少两个值','',
         '只多知道一件事，恰好接满三线的站有奇数个，还是偶数个。没有必要知道任何站名。两对原本无法区分的形状中，三线站个数分别为 1 对 0、2 对 1。按这个量的奇偶可分开。完全不带额外信息办不到，因为原来确有歧义。','',
         '## 恰好漏一次，最少六个值','',
         '下界来自下面的两张残图。每张都可以由六种原物漏一条相遇而来。要从那个残图无误还原，这六种必定要能分开。上界来自一张公开分配表，对任何可能混淆的两个候选都给不同的号。用到六种号就能让所有残图中的所有候选各不相同。检查了每种原物的每种删法。','',
         '| 残图 | 同时相容的六种原物及其号 |','|---|---|']
    for key,items in z['lower'].items():
        desc='、'.join(k+'（'+str(z['colors'][k])+'）' for k in items)
        out.append(f'| {key} | {desc} |')
    out+=['','这六个号是专门设计的，接收者还得懂得那张分配表。它们没有进入任何会话。把计算者设计的纠错方法算成自发记忆，会答错问题。','',
          '## 同一地块种子中，真实两件原物在漏记后相撞的全部情况','',
          '不同形状的两件分别漏掉一次相遇。两人不知道彼此，更没有做过删改。以下删除由观察者做。括号里是各候选在原图与改接图中重装可取的最高分。','',
          '| 实际原物 | 另一件 | 可共同留下的残图 | 所有候选及上限 A / B |','|---|---|---|---|']
    for v in z['pairs']:
        link=lambda k:f'[{k}](live/{k}.md)'
        desc='、'.join(k+f'（{i} / {j}）' for k,(i,j) in v['best'].items())
        out.append(f"| {link(v['left'])} | {link(v['right'])} | {v['result']} | {desc} |")
    out+=['','## 逐个标号核对','',
          '| 原形 | 三线站数的奇偶 | 六种标记之一 |','|---|---:|---:|']
    for k in sorted(z['colors']):
        out.append(f"| {k} | {z['triple_parity'][k]} | {z['colors'][k]} |")
    out+=['','这里的 2 和 6 均为另附标记可取值的最小个数，取决于已知目录和具体缺损模型。每张图都当作可能，要求零错误。未估计平均信息量，也没说带六个数字才能恢复一件实物。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=result()
    print(z['n'],len(z['lower']),len(z['pairs']))
    rr.write_files({'six.json':dump(z)+'\n','SIX.md':note(z)},'--write' in sys.argv)
