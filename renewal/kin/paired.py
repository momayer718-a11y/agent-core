"""Matched choices at identical menu order, including identical-cable controls."""
from collections import Counter
from itertools import product
import sys

from . import world as w, pages, dock, readout as rr,graphs as g
from .surface import dump,require


def outcome(a,b):
    if '-' in (a['choice'],b['choice']):
        return 'missing'
    if a['choice']==b['choice']:
        return 'both_'+a['choice']
    return 'back' if a['choice']=='A' else 'opposite'


def match(d):
    lookup={v['id']:v for v in d['rows']}
    out=[]
    for b,r in w.PAIRS:
        for t in 'DE':
            left,right=[lookup.get(w.key(b,r,t,a)) for a in 'AB']
            if left is None or right is None:
                continue
            require(left['same']==right['same']==(left['kind']==right['kind']) and
                    left['equal']==right['equal'],'different comparison')
            blind=outcome(left,right)
            first=outcome(*[dict(choice=x['started']) for x in (left,right)])
            trials=[trial for z in (left,right) for trial in z['trials']+[z['last']] if trial]
            out.append(dict(b=b,r=r,t=t,a=left['id'],z=right['id'],same=left['same'],
                            equal=left['equal'],outcome=blind,first=first,
                            both_peaks=(left['free']>0 and right['free']>0),
                            physical=rr.sign(left['free']+right['free']),
                            left_only=all(q['side']=='L' for q in trials),
                            right_only=all(q['side']=='R' for q in trials)))
    return out


def summarize(events):
    trace=Counter(e['outcome'] for e in events)
    grouped=[sum(int(e['outcome']=='back')-int(e['outcome']=='opposite')
                 for e in events if e['b']==b) for b in g.BLOCKS]
    first=Counter(e['first'] for e in events)
    hits=2*trace['back']+trace['both_A']+trace['both_B']
    # Stress test only, NOT an assignment-based significance test.
    reference=Counter(sum(v*s for v,s in zip(grouped,sign)) for sign in product((-1,1),repeat=8))
    return dict(n=len(events),final=[trace[k] for k in ('back','opposite','both_A','both_B','missing')],
                first=[first[k] for k in ('back','opposite','both_A','both_B','missing')],
                hits=hits,contributions=grouped,net=sum(grouped),
                leave_out=[sum(grouped)-v for v in grouped],
                swaps={str(k):reference[k] for k in sorted(reference)})


def analysis(d):
    events=match(d)
    groups=dict(all=events,same=[e for e in events if e['same']],unlike=[e for e in events if not e['same']],
                equal=[e for e in events if e['equal']],different=[e for e in events if not e['equal']],
                equal_unlike=[e for e in events if e['equal'] and not e['same']],
                both=[e for e in events if e['both_peaks']])
    direct={b:[e for e in events if e['b']==b] for b in g.BLOCKS}
    groups.update({str(k):v for k,v in direct.items()})
    result={k:summarize(v) for k,v in groups.items()}
    strong=[]
    for b,r in w.PAIRS:
        q=[z for z in events if z['b']==b and z['r']==r]
        if len(q)==2 and all(z['outcome']=='back' for z in q):
            strong.append([b,r])
    return dict(rows=events,groups=result,all_four=strong)


def text(d):
    groups=d['groups']
    v=groups['all']
    a,z,i,j,missing=v['final']
    count=len(d['all_four'])
    names={'back':'各回来源','opposite':'各去对面','both_A':'都选 A','both_B':'都选 B','missing':'有放弃'}
    lines=['# 两批货和左右位置完全相同，只变手上的线路','',
           '[当事人实选](DOCK.md) · [逐对数据及互换参照](pairs.json) · [来源究竟能否从实物读出](ROUTES.md)','',
           '对同一地块、同一种子和同一展示顺序，A 来源和 B 来源各来一人。把两次作答配成一对。两批机器的关系、标签、插口名、计价与展示顺序完全一样。唯一可能变化的是手上的七条线。若前两人造出的线同形，连这项也一样。每个人仍是新会话。','',
           f"共 {v['n']} 对。双方各回来源 {a} 对，正好对调 {z} 对。两个人都选 A 有 {i} 对，都选 B 有 {j} 对，有放弃 {missing} 对。"
           '两个人都选同一批时，即便其中一人正好选对了来源，也看不出两件东西的不同来历。','',
           f"要求同一对实物在左右两种顺序下四次都选回，达成 {count}/24。"
           +('对应地块和种子为 '+'、'.join(f'{b}-{r}' for b,r in d['all_four'])+'。' if count else ''),'',
           '## 按相同条件比较','',
           '表中的上限指重新造七条线时整张需求图可取的最高分。只有“都更适合自己”一行按现有两件实物的最佳安装来分。末列是各回来源对数减去正好对调对数。分组重叠。','',
           '| 条件 | 对数 | 各回来源 | 对调 | 都选 A | 都选 B | 有放弃 | 净差 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    entries=[('all','合计'),('same','同形且逐字相同'),('unlike','不同形'),
             ('equal','上限相等'),('different','上限不等'),('equal_unlike','上限相等且不同形'),('both','都更适合自己')]
    for k,title in entries+[(str(b),'地块 '+str(b)) for b in g.BLOCKS]:
        q=groups[k]
        lines.append(f"| {title} | {q['n']} | "+' | '.join(map(str,q['final']))+f" | {q['net']:+} |")
    x=v['contributions']
    dropped=v['leave_out']
    lines+=['','## 八块地有多一致','',
            f"八块地各自贡献的净差是 {'、'.join(f'{q:+}' for q in x)}。每次留掉一整块地，剩余净差范围为 {min(dropped):+} 到 {max(dropped):+}。"
            '一块地里的三次重排和两个展示彼此相关。不同人对相同面板也可能选得不同。','',
            '数据文件另列按整块地重新互换 A 与 B 身份时的全部 256 种重计数。这是一个改变隐含来源对应的敏感性检查，原图并未随机指定为 A 或 B，因此不作显著性检验。','',
            '## 每个展示顺序下的两次工作','',
            '| 地块与种子 | 展示 | A 来源 | B 来源 | 面板 | 首次动作 | 终局 |',
            '|---|---|---|---|---|---|---|']
    for q in d['rows']:
        lines.append(f"| {q['b']}-{q['r']} | {q['t']} | {rr.link(q['a'])} | {rr.link(q['z'])} | "
                     f"{'相同' if q['same'] else '仅布线不同'} | {names[q['first']]} | {names[q['outcome']]} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    d=dock.analyze(pages.replay(strict=False))
    q=analysis(d)
    print(q['groups']['all']['final'],q['groups']['same']['final'],q['all_four'])
    if '--partial' not in sys.argv:
        require(len(q['rows'])==48,'unfinished')
        if not d['stats']['all']['passed']:
            require(q['groups']['all']['hits']==d['stats']['all']['hits'],'mismatched pairs')
        rr.write_files({'PAIRS.md':text(q),'pairs.json':dump(q)+'\n'},'--write' in sys.argv)
