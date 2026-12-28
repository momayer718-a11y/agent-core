"""Count possible tomorrows under address changes invisible to all current probes.
The replay acts on the observer's copies only. All real effects come from saved successors.
"""
from itertools import permutations,product
from . import world as w,metrics as m,pages
from .relay import world as rw,pages as rp,metrics as rm
from .surface import require,dump
from .report import sample_link

FRESH=sorted(m.groups(1)-m.groups(0))
ROW=[tuple(sorted(a for a in m.winners(1) if a[0]==j)) for j in FRESH]
NEW=set().union(*ROW)
MAPS=[dict(zip(sum(ROW,()),sum(pair,()),strict=True))
      for pair in product(*(permutations(q) for q in ROW))]


def validate():
    require(FRESH==[122,123] and len(NEW)==6 and len(MAPS)==36,'unexpected intervention')
    require(len({tuple(p.items()) for p in MAPS})==36,'duplicate assignments')
    for perm in MAPS:
        require(set(perm)==set(perm.values())==NEW,'bad support')
        require(all(v[0]==u[0] for u,v in perm.items()),'row changed')
        require({perm.get(a,a) for a in w.ACTIONS}==set(w.ACTIONS),'map not bijective')
        require(all(w.dose(a,e)==w.dose(perm.get(a,a),e)
                    for a in w.ACTIONS for e in w.STATES),'visible difference')
    for b in w.seeds(1)+w.seeds(2)+rw.SEEDS:
        for x in NEW:
            yes=[{i for i,p in enumerate(MAPS) if w.transmit(b,p[x],k)==1} for k in 'KD']
            require(len(yes[0])==len(yes[1])==12 and not yes[0]&yes[1],'bad alternatives')
    return dict(maps=len(MAPS),permutations_per_row=6,scores=len(w.ACTIONS)*7*len(MAPS))


def variants(b,k,act,maps):
    require(k in ('K','D'),'wrong branch')
    return [p for p in maps if m.row(b,1,p.get(act,act),k)['echo']]


def primary(h,a):
    out=[]
    g=w.waves(a)[1]
    for b,k in product(w.seeds(a),'KD'):
        x=h[w.key(g,b,k)]
        if x['case']['incident']!=1:
            continue
        successor=h[w.key(g+1,b,k)]
        used=w.action(x) in NEW
        y=m.event(x)
        require(y['novel']==used and successor['case']['incident']==y['result'],'handoff changed')
        n=len(variants(b,k,w.action(x),MAPS))
        require(n==(12 if used else 0),'assignment count')
        out.append(dict(id=x['case']['id'],child=successor['case']['id'],real=y['echo'],matches=n))
    return out


def pair(b,k,first,keep,rotate):
    frozen=variants(b,k,first,MAPS)
    require(len(frozen)==12 and m.row(b,1,first,k)['echo'],'not an actual initial success')
    require(all(p[first]==first for p in frozen),'changed first handoff')
    def count(maps):
        both=[(m.row(b,1,p.get(keep,keep),k)['echo'],m.row(b,1,p.get(rotate,rotate),k)['echo'])
              for p in maps]
        return dict(n=len(maps),keep=sum(v[0] for v in both),
                    rotate=sum(v[1] for v in both),both=sum(all(v) for v in both))
    def expected(act):
        if act not in NEW:
            return 0
        if first==act:
            return 12
        return 0 if first[0]==act[0] else 4
    locked=count(frozen)
    require([locked[t] for t in ('keep','rotate')]==[expected(keep),expected(rotate)],'condition mismatch')
    return dict(locked=locked,changed=count(MAPS))


def relay(h):
    results=rm.results(h)
    active=[]
    for q in results['rows']:
        if not q['root_echo']:
            continue
        first=rw.action(h[q['root']])
        mid=[rw.action(h[q[t]['id']]) for t in ('keep','rotate')]
        checks=pair(q['seed'],q['branch'],first,*mid)
        active.append(dict(seed=q['seed'],branch=q['branch'],root=q['root'],
                    second=[q[t]['id'] for t in ('keep','rotate')],
                    children=[q[t]['child'] for t in ('keep','rotate')],
                    real=[q[t]['twice'] for t in ('keep','rotate')],repeat=[a==first for a in mid],**checks))
    require(len(active)==results['eligible']['n'],'bad denominator')
    return active

def render():
    check=validate()
    p=[v for a in (1,2) for v in primary(pages.replay(a),a)]
    r=relay(rp.replay(1))
    z=dict(instrument=check,primary=p,relay=r)
    lines=['# 如果只错一个明天','',
        '[问题与时点](../fieldnotes/449-a-world-until-tomorrow.md) · [计算](unseen.py) · '
        '[数据](unseen.json) · [实际接力](relay/observations.md)','',
        '设想有人保留了所有访客能见的当下，也知道上代实际送来了什么。他能提前断定这一代会送出什么吗？','',
        '## 一模一样的今天','',
        '在 122 行把三个位置背后的末端作用 1、4、6 任意互换。在 123 行另将 1、3、5 任意互换。'
        '两行各六种排列，共 36 种，含原样。当前是哪个条件，对每行三项的得分一视同仁。'
        '物理位置、列表次序、气息和工具都不变。'
        f"对全部 882 个位置和七种入射一共做了 {check['scores']:,} 次逐值比较，差异为零。"
        '预演只能查其中一个值，所以在这两行的六处，预演再多也不能排除别的出口。','',
        '若在条件 1 下已落在新增满分位置，36 种中有 12 种在 K 下能把 1 传给下一代，另有不重叠的 12 种在 D 下能。'
        '在条件 1 下若没有落在这六处，怎么换也不会变成合格的续写。'
        '这是隐藏地址未知时一族可能的装置。若知道实际编号，就能算出唯一的后果。','',
        '## 主实验，两代使用不同的时钟','',
        '只列 K 或 D 确实从初代得到条件 1 的所有第二代。它们发出的后果由各自真实第三代核对。'
        '把第二代地址换位不影响第一代。末列只对原本那条路重算。','',
        '| 第二代 | 真正收到的人 | 实际续写 | 同样今天可续写的排列数 |','|---|---|---|---:|']
    for v in p:
        lines.append(f"| {sample_link(v['id'])} | {sample_link(v['child'])} | "
                     f"{'是' if v['real'] else '否'} | {v['matches']}/36 |")
    lines+=['','## 额外接力，各代共享同一个时钟','',
        '开局由主持人给定条件 1。这里按真实第一代实际把它续写出去的路入列。'
        f'一共 {len(r)}/18 个时钟入列。其余未成功的时钟在[完整表](relay/observations.md)中保留。','',
        '若要求从第一代起地址就固定，36 种中只有 12 种符合第一次成功。它们把第一代用过的位置锁死。'
        '这一行的另两个位置不能再给出同一作用，另一行仍可自由排列。若容许在第二代才重新排列，'
        '则又有全部 36 种可能。原序和换序共用同一套地址，不能为两人各挑一种。','',
        '下表斜杠依次表示原序、换序、二者同时满足的排列数。括号里的“同”表示第二代又停在初代的位置，'
        '“异”也包括放弃。','',
        '| 首位 | 第二代两个落点与初代的关系 | 实际接到 1 的第三代 | 固定，12 种中 | 重排，36 种中 |',
        '|---|---|---|---:|---:|']
    def link(k):
        return f'[{k}](relay/visits/{k}.md)'
    for row in r:
        second='、'.join(link(k)+('（同）' if t else '（异）')
                         for k,t in zip(row['second'],row['repeat'],strict=True))
        real='、'.join(link(k) for k,t in zip(row['children'],row['real'],strict=True) if t) or '无'
        def counts(t):
            return ' / '.join(str(row[t][n]) for n in ('keep','rotate','both'))
        lines.append(f"| {link(row['root'])} | {second} | {real} | {counts('locked')} | {counts('changed')} |")
    if not r:
        lines.append('| — | 无入列时钟 | — | — | — |')
    lines+=['','复用一个已被成功交接标定的位置，在固定时钟里必能重现它的作用。'
        '只要允许隐藏地址另换一次，相同的预演与相同的动作就不够了。'
        '这条推断依赖观察者知道上一次成功的位置。访客没有这项权限。'
        '枚举检查的是可辨认性，无需把这些解释当作等概率抽样。没有重开世界或补派访客。']
    return {'unseen.json':dump(z)+'\n','TOMORROW.md':'\n'.join(lines)+'\n'}
