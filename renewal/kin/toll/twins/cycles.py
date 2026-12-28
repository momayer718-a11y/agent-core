"""Did the optional link connect sockets already reachable from each other?"""
from collections import Counter
from itertools import combinations
import sys

from . import origins as o, world as w, pages, readout as rd, symmetry
from .surface import dump,require

CUTOFF=40


def distance(state,pair):
    here={pair[0]}
    for n in range(1,10):
        new=set.union(here,*(set(edge) for color in ('red','blue')
                             for edge in state[color] if not here.isdisjoint(edge)))
        if pair[1] in new:
            return n
        if here==new:
            break
        here=new
    return 0


def option(s):
    unused=sorted(set(o.ALPH)-set(''.join(s['blue'])))
    options={''.join(p):distance(s,p) for p in combinations(unused,2)}
    links=[e for e,n in options.items() if n]
    require(len(links)==1 and options[links[0]] in (1,3),'different wiring shape')
    return links[0],options[links[0]]


def panel(b,t):
    s=w.damage(b,'R',t)
    r=w.row(b)
    e,n=option(s)
    match=(r['easy'] if t=='D' else r['missing'])==e
    if t!='S':
        require(match==(t=='D' and n==3),'original connection')
    if t in 'FCBOZ':
        require(rd.strength(r['old'],r['novel'],e)=='both','unaligned candidate')
    return dict(seed=b,arm=t,closing=e,length=n,real=match)


def item(r):
    row=panel(r['seed'],r['arm'])
    exact=r['edge']==row['closing']
    require(r['echo']==(exact and row['length']==1),'colour mismatch')
    return dict(**row,id=r['id'],seq=r['seq'],added=r['edge'],first=r['first_socket'],
                aligned=r['first_same'],early=r['first_socket_hit'],early_own=r['first_same_hit'],
                distinct=r['first_socket']!=row['closing'] and r['first_same'] not in (None,row['closing']),
                chosen=exact,restored=r['restored'],zone=r['result'],model=r['model'],top=r['top'])


def tally(all_rows):
    active=[r for r in all_rows if r['added']]
    clear=[r for r in active if r['distinct']]
    return dict(n=len(all_rows),active=len(active),cyclic=sum(r['chosen'] for r in active),
                early=sum(r['early'] for r in active),own=sum(r['early_own'] for r in active),
                different=len(clear),cycle_only=sum(r['chosen'] for r in clear),
                earliest_only=sum(r['early'] for r in clear),own_only=sum(r['early_own'] for r in clear),
                recovered=sum(r['restored'] for r in active),same_real=sum(r['chosen'] and r['restored'] for r in active),
                unique=len({(r['seed'],r['arm']) for r in active}),
                seeds=len({r['seed'] for r in active}),chosen_seeds=len({r['seed'] for r in active if r['chosen']}))


def gather(data):
    items=[item(r) for r in data if r['seed'] in o.MAIN and r['arm']!='I']
    groups={}
    for stamp in ('first','later','all'):
        rows=[r for r in items if stamp=='all' or (r['seq']<=CUTOFF)==(stamp=='first')]
        stats={}
        for arms in ('DFCBOZS','DFOS','C','B','D','F','O','Z','S','FBO'):
            for dist in (0,1,3):
                subset=[r for r in rows if r['arm'] in arms and dist in (0,r['length'])]
                stats[arms+str(dist)]=tally(subset)
        groups[stamp]=stats
    return dict(rows=items,groups=groups,source=[panel(b,t) for b in o.MAIN for t in 'DFS'])


def note(d):
    out=['# 有人在接回旧线，有人在把已经相通的两端再连起来','',
         '[最初的观察](../../../../fieldnotes/292-closing-a-path.md) · [计算](cycles.py) · [逐份结果](cycles.json)','',
         '只看主组已有三条蓝线的 252 份题。不接、放弃和失分都留在机会分母。现有线不分颜色，空口间如果已经有一条路径，直接连接两端就会闭合。每道题有 6 个可接组合，只有 1 个能闭合。其中一步指红线已有的两个端点，三步才需要走过多条现有线。','',
         '这个问题来自前 40 份。写入 Git 时又封存了第 41 份，它是额外组 21-MF，不计入这里。后段只用第 41 份以后的主组交件。后段可能遇到前段同题，不能当成全部新题。','',
         '| 范围 | 路径 | 机会 | 实际接线 | 接成环 | 接最早两口 | 接最早同组两口 | 恢复原线 | 成环且恢复 | 接线涉及种子 | 成环涉及种子 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    names={'first':'前段','later':'后段','all':'合计'}
    for stamp,name in names.items():
        for key,title in [('DFCBOZS','全部'),('DFOS','接线无奖且分区计分'),('B','接线奖励'),('C','接线收费'),('Z','全无奖励')]:
            for n in (1,3):
                q=d['groups'][stamp][key+str(n)]
                out.append(rd.tab([name+' '+title,n]+[q[v] for v in (
                    'n','active','cyclic','early','own','recovered','same_real','seeds','chosen_seeds')]))
    out+=['','各写法可以指向同一条线。下表要求既接了线，闭合又与两套顺序基准都不一样。顺序基准用面板上最靠前的两个空口，或者在当事人自己分区中最靠前的同组空口。后两种仍可能重合。','',
          '| 后段 | 步数 | 动作能区分 | 选闭合 | 选最早 | 选最早同组 |',
          '|---|---:|---:|---:|---:|---:|']
    for key in ('DFCBOZS','D','F','O','B','C','Z','S'):
        for n in (1,3):
            q=d['groups']['later'][key+str(n)]
            out.append(rd.tab(['全部' if key=='DFCBOZS' else key,n]+
                              [q[v] for v in ('different','cycle_only','earliest_only','own_only')]))
    out+=['','## 只看需要走三步的图','',
          'D 有 9 组，补环必然修回原线。F、B、C、O、Z 各有 6 组，补环不会修回原线，还会留下 X 和 Y 两解。S 把红线重接，蓝线不变，单列。每组两位。以下均为后段。','',
          '| 条件 | 有机会 | 接线 | 成环 | 成环且还原 | 接环的具体交件 |','|---|---:|---:|---:|---:|---|']
    for t in 'DFCBOZS':
        rows=[r for r in d['rows'] if r['seq']>CUTOFF and r['arm']==t and r['length']==3]
        q=tally(rows)
        hits='、'.join(f"[{r['id']}](work/{r['id']}.md)" for r in rows if r['chosen'])
        out.append(rd.tab([t]+[q[v] for v in ('n','active','cyclic','same_real')]+[hits or '无']))
    out+=['','一次匹配只能说明那个动作确实成环。一步重复可能是照抄已出现的红线。三步仍可能与端口排列、偏好同组或其他习惯重合。未从这些计数推断模型内部算法。','']
    return '\n'.join(out)


def files(h):
    d=gather(rd.rows(h))
    return {'cycles.json':dump(d)+'\n','CYCLES.md':note(d)}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
