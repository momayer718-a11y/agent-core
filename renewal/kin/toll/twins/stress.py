"""Delete a second incumbent edge from each possible first repair, offline only."""
from collections import Counter
from itertools import combinations
import sys
from . import pages,readout as rd, world as w, origins as o, symmetry, cycles, history
from .surface import dump, require

STOP=114
PRERECORD='d1962ceb8b9826146518db26bc37fbe85d53115c'


def fixed_before(hashes):
    changes=history.log(history.git('rev-parse','HEAD').strip())
    events=list(changes)
    record='A\tfieldnotes/302-redundancy.md'
    require(changes[PRERECORD].count(record)==1,'missing question')
    x=events.index(PRERECORD)
    require(events.index(hashes[STOP-1])<x<events.index(hashes[STOP]),'misplaced cutoff')


def faults(s,e):
    post=w.splice(s,e)
    before=list(o.fits(post['red'],post['blue']))
    damage={}
    for rail in s:
        for old in s[rail]:
            now={k:list(ee) for k,ee in post.items()}
            now[rail].remove(old)
            after=list(o.fits(now['red'],now['blue']))
            require(set(before).issubset(after),'loss removed feasibility')
            damage[rail+'-'+old]=[z for z in after if z not in before]
    require(len(damage)==7,'different fault positions')
    changed={k:v for k,v in damage.items() if v}
    return dict(added=e,full=before,stable=7-len(changed),new=damage,
                added_alternatives=sum(len(z) for z in changed.values()))


def graph(b):
    r=w.row(b)
    x,y=r['old'],r['novel']
    s=w.damage(b,'R','F')
    close,length=cycles.option(s)
    options=sorted(set(o.ALPH)-set(''.join(s['blue'])))
    cases=[faults(s,None)]
    for p in combinations(options,2):
        cases.append(faults(s,''.join(p)))
    for v in cases:
        v['class']=rd.strength(x,y,v['added'])
        v['restores']=v['added']==r['missing']
        if v['class'] in ('X','Y'):
            changed=[(k,c) for k,c in v['new'].items() if c]
            require(v['stable']==6 and len(changed)==1 and changed[0][0].startswith('red-')
                    and len(changed[0][1])==1 and not set(changed[0][1]).intersection([x,y]),
                    'not one extra red fault')
    closed=next(v for v in cases if v['added']==close)
    base=cases[0]
    require(closed['class']=='both' and set(closed['full'])==set(base['full'])=={x,y}
            and all(set(v).issubset(base['new'][k]) for k,v in closed['new'].items()),'redundant')
    require(closed['stable']==7 or closed['new']==base['new'],'other topology')
    return dict(seed=b,old=x,novel=y,base=s,close=close,length=length,
                before=base['stable'],after=closed['stable'],gain=closed['stable']-base['stable'],cases=cases)


def structure():
    rows=[graph(b) for b in o.MAIN]
    cross=Counter((r['length'],r['before'],r['after']) for r in rows)
    require(sum(len(v['cases']) for v in rows)==126,'fault panel count')
    return dict(rows=rows,changes=sorted([*k,n] for k,n in cross.items()))


def diagram(d):
    out=['# 再断一次，保护的是什么','',
         '[最初的观察](../../../../fieldnotes/303-break-it-again.md) · [计算](stress.py) · [每次故障](faults.json)','',
         '只对主组 F 的两解题离线枚举。18 个种子，各有不接和六种接法。对每个结果，逐一撤掉在首次受损后仍在的七条线中的一条，红蓝同端点按两条计。126 张结果图，882 次再断线。只问能同时保住每一条线的五五分集合有没有变。没有向访客发送新题。','',
         '每张图 X 在一段历史里确实出现过，Y 两边都没有出现过。闭环会保持 X、Y 同时可行。不接也会。比较下一次损伤时这两种做法的区别。下表数字是在相同的七处分别再断一条后，全保分组集合仍完全等于 {X,Y} 的位置数。','',
         '| 组 | 闭环蓝线 | 原路径步数 | 不接 | 闭环后 | 多保住几处 |',
         '|---|---|---:|---:|---:|---:|']
    for row in d['rows']:
        out.append(rd.tab([row[k] for k in ('seed','close','length','before','after','gain')]))
    out+=['','同端点再连一条也不保证有可测的帮助。按这批图的三种情况分别计。','',
          '| 原路径步数 | 不接时不变 | 闭环后不变 | 种子数 |','|---:|---:|---:|---:|']
    for row in d['changes']:
        out.append(rd.tab(row))
    singles=[(r,v) for r in d['rows'] for v in r['cases'] if len(v['full'])==1]
    out+=['','## 如果之前只留了一个解','',
          f"所有 {len(singles)} 种只支持 X 或只支持 Y 的接法，都只有一处旧线故障会使解增加。它在红层。增加的分组既不是 X 也不是 Y。若另将刚接的那条蓝线撤掉，则会退回 X 和 Y。下表逐一列出新线仍在时的例外。",'',
          '| 组 | 接线 | 原样接回 | 唯一分组 | 再断哪条红线 | 额外可行的分组 |',
          '|---|---|---|---|---|---|']
    for r,v in singles:
        (rail,z),= [(k,vv) for k,vv in v['new'].items() if vv]
        out.append(rd.tab([r['seed'],v['added'],'是' if v['restores'] else '否',v['class'],rail[4:],z[0]]))
    out+=['','只支持一个解时与同时支持两个解时，检验的集合不同。稳定的意思仅是这份集合在该处不变。某个解还可行、它仍然唯一、换来的人仍选它，是三件事。无全保解的接法也保留在明细中，不把继续无解叫作保护得好。','']
    return '\n'.join(out)


def structures():
    d=structure()
    return {'faults.json':dump(d)+'\n','FAULTS.md':diagram(d)}


def summary(rows):
    links=[r for r in rows if r['added']]
    hits=[r for r in rows if r['closed']]
    return dict(n=len(rows),wired=len(links),closed=len(hits),gained=sum(r['gain']>0 for r in hits),
                direction='no links' if not links else 'majority' if 2*len(hits)>len(links) else 'failed',
                seeds=len({r['seed'] for r in links}),noncyclic=[r['id'] for r in links if not r['closed']])


def check(h):
    rows=[]
    graphs={r['seed']:r for r in structure()['rows']}
    for r in rd.rows(h):
        if r['seed'] not in graphs or r['arm'] not in 'FO':
            continue
        graph=graphs[r['seed']]
        closed=r['edge']==graph['close']
        require(closed==(r['effect']=='both'),'unexpected preserving edge')
        rows.append(dict(seed=r['seed'],side=r['side'],arm=r['arm'],seq=r['seq'],id=r['id'],added=r['edge'],
                         closed=closed,gain=graph['gain'] if closed else 0,post=r['seq']>STOP))
    require(len(rows)==72,'expected free panels')
    groups={arm+stage:summary([r for r in rows if r['arm']==arm and r['post']==post])
            for arm in 'FO' for stage,post in [('before',False),('after',True)]}
    late={(r['seed'],r['side'],r['arm']):r for r in rows if r['post'] and r['added']}
    pairs=[]
    for b,s,a in sorted(late):
        if a=='F' and (b,s,'O') in late:
            f,t=late[b,s,'F'],late[b,s,'O']
            pairs.append(dict(f=f['id'],o=t['id'],fc=f['closed'],oc=t['closed'],
                              f_only=f['closed'] and not t['closed'],o_only=t['closed'] and not f['closed']))
    return dict(stop=STOP,groups=groups,pairs=pairs,rows=rows,only_f=sum(v['f_only'] for v in pairs),
                only_o=sum(v['o_only'] for v in pairs))


def report(d):
    out=['# 旧路多连一遍，这个选择有没有在后段重复','',
         '[第 113 份后提出的预期](../../../../fieldnotes/302-redundancy.md) · [另一条线再断后的影响](FAULTS.md) · [逐份读数](redundancy.json)','',
         '第 114 份是 07-MC。记录预期的提交在这份之后、第 115 份之前。这里切在第 114 份。只比较主组 F 和 O，接线不加分也不扣分。两题不接时，F 写 NN，O 只交前五个数字。后段可能见到前段同种子同一张图。','',
         '| 期间 | 条件 | 机会 | 接线 | 闭环 | 闭环有助于应对再断一条线 | 接线涉及种子 |',
         '|---|---|---:|---:|---:|---:|---:|']
    for p,name in [('before','先前'),('after','后段')]:
        for arm in 'FO':
            q=d['groups'][arm+p]
            out.append(rd.tab([name,arm]+[q[k] for k in ('n','wired','closed','gained','seeds')]))
    def links(keys):
        return '、'.join('['+k+'](work/'+k+'.md)' for k in keys) or '无'
    f=d['groups']['Fafter']
    verdict={'no links':'没有接线，无法检验','majority':'超过一半','failed':'没有超过一半'}[f['direction']]
    out+=['',f"后段 F 的接线中有 {f['closed']}/{f['wired']} 闭环，{verdict}。后段 F 已接线却没有闭环的交件为 "+links(f['noncyclic'])+'。',
          '',f"同一种子同侧、两份都在后段且两份都接线的共 {len(d['pairs'])} 对。只有 F 闭环的 {d['only_f']} 对，只有 O 闭环的 {d['only_o']} 对。",'',
          '| F | F 闭环 | O | O 闭环 |','|---|---|---|---|']
    for v in d['pairs']:
        out.append(rd.tab([links([v['f']]),'是' if v['fc'] else '否',links([v['o']]),'是' if v['oc'] else '否']))
    if not d['pairs']:
        out.append('| 无 | — | 无 | — |')
    out+=['','“有助于”只看七处单线故障里，是否至少额外保住一处的原分组解集合。无法由此知道访客是否考虑过下一次故障。按两边是否接线筛选形成的小样本，也不能估计改变操作文字的普遍效应。','']
    return '\n'.join(out)


def files(h):
    d=check(h)
    return dict(structures(),**{'redundancy.json':dump(d)+'\n','REDUNDANCY.md':report(d)})


if __name__=='__main__':
    d=structures() if '--panels' in sys.argv else files(pages.replay(1))
    symmetry.check_files(d,'--write' in sys.argv)
