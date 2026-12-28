"""Hide recorded answers in the observer's copy. Enumerate equal-score histories.

Every pair of admissible early answers generates precisely the observed two
panels. The two actual last answers are always compared against the same pair.
No new visits or private data are used.
"""
from collections import Counter
from itertools import product
import sys

from . import authorship, biography, first, pages, surface, theory, world as w
from .surface import dump, require
from .yesterday import digits

PRICES='PU'
MODES=('scores','match')
PATHS=('constant','late','return','start','other')


def kind(x,y,z):
    if y==z:
        return 'constant' if x==y else 'late'
    if x==z:
        return 'return'
    return 'start' if x==y else 'other'


def tests(k,r):
    return tuple(w.decode(k,dict(case=r['case'],answer=t)) for t in r['tests'])


def keep_trials(values,actual,tried):
    return [v for v in values if all((v==t)==(actual==t) for t in tried)]


def possible_middle(k,r):
    b=int(k[:2])
    real=w.outcome(b,r)
    score=r['answer']['score']
    visible=set(theory.candidates(real))
    priced={z for z in theory.CELLS if surface.evaluate(r['view'],w.displayed(b,2,z))['score']==score}
    rotated={z for z in theory.CELLS if w.trace(z,w.layout(b)['rotors'][2])==real}
    require(rotated<=visible and len(visible)==6,'invalid contact constraint')
    return dict(visible=visible,priced=visible&priced,rotated=rotated,both=rotated&priced)


def history_set(a,b,last):
    require(a and b,'no admissible history')
    return sorted({tuple(kind(x,y,z) for z in last) for x,y in product(a,b)})


def describe(k,r,s,last):
    b=int(k[:2])
    x,y=w.decode(k,r),w.decode(k,s)
    z=[w.decode(k+p,last[k+p]) for p in PRICES]
    require(all([x,y,*z]),'needs three actual partitions')
    def show(values):
        return sorted(digits(b,v) for v in values)
    a=biography.possibilities(k,r)
    options=possible_middle(k,s)
    c=options['both']
    require(x in a and y in c,'original missing')
    tx,ty=tests(k,r),tests(k,s)
    entry=dict(id=k,local=first.describe(k,r)['local'],score=s['answer']['score'],
               evidence={label:show(v) for label,v in options.items()},
               actual=[digits(b,v) for v in [x,y,*z]],real=[kind(x,y,v) for v in z],
               first_trials=[digits(b,v) for v in tx],middle_trials=[digits(b,v) for v in ty])
    for mode in MODES:
        if mode=='match':
            a=keep_trials(a,x,tx)
            c=keep_trials(c,y,ty)
        entry[mode]=dict(first=show(a),middle=show(c),joint=history_set(a,c,z))
    return entry


def count(rows,mode):
    out=dict(n=len(rows),first_unique=0,middle_unique=0,pairs=0,by_price={})
    out['unique']={label:sum(len(r['evidence'][label])==1 for r in rows)
                   for label in ('visible','priced','rotated','both')}
    for r in rows:
        m=r[mode]
        out['first_unique']+=len(m['first'])==1
        out['middle_unique']+=len(m['middle'])==1
        out['pairs']+=len(m['first'])*len(m['middle'])
    for j,p in enumerate(PRICES):
        actual=Counter(r['real'][j] for r in rows)
        possibilities=[{pair[j] for pair in r[mode]['joint']} for r in rows]
        by={}
        for term in ('same',*PATHS):
            accepted={'constant','late'} if term=='same' else {term}
            lo=sum(v<=accepted for v in possibilities)
            hi=sum(bool(v&accepted) for v in possibilities)
            real=sum(actual[v] for v in accepted)
            require(lo<=real<=hi,'history excluded')
            by[term]=[lo,real,hi]
        out['by_price'][p]=by
    return out


def gather(x,y,z):
    rows=[describe(k,x[k],y[k],z) for k in authorship.KEYS]
    sets={'all':rows,'K':[r for r in rows if r['local']],'C':[r for r in rows if not r['local']],
          'lost':[r for r in rows if r['score']<24]}
    return dict(rows=rows,groups={name:{mode:count(group,mode) for mode in MODES}
                                  for name,group in sets.items()})


def note(d):
    table=first.tab
    labels={'all':'全部','K':'第一代按槽','C':'第一代全体','lost':'第二代失分'}
    lines=['# 去掉前两班的答案，能从环境中认出多少次重现','',
           '[提出问题的时点](../../../fieldnotes/278-middle-hidden.md) · [逐份候选](hidden.json) · [程序](hidden.py) · [独立核对](test_hidden.py) · [原始实访](THIRD.md)','',
           '三代结束后的观察者复算。遮住两次最终分组，但保留实际任务、工艺、试算、分数和机器留下的两张清单。先前的名字依照事前映射对齐。同一份中间交件必须同时解释两份第三代题面。没有增加实访，也没把额外资料发给来访者。','',
           '## 多少条路线只剩一个可能的第二代分组','',
           '| 范围 | 路线 | 只有新清单 | 再知旧题与旧得分 | 改为另知第二次转盘 | 两种证据都给 | 另知与试算是否一致 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for name,pair in d['groups'].items():
        r=pair['scores']
        lines.append(table([labels[name],r['n']]+[r['unique'][v] for v in ('visible','priced','rotated','both')]
                           +[pair['match']['middle_unique']]))
    lines+=['','只从第三代拿到的四对接触出发，假定前人确实按组留下接触，126 种分组中有 6 种都能做到。两种额外资料分开添加。旧题与旧得分要求候选在原来那张清单上得到相同分数。第二次转盘要求它按既定次序在组内配对，给出逐项相同的新清单。没有借用访客身份或对模型内部过程的假设。','',
            '最后一列加入额外的事实。比如实际交件和第二次试算分组相同，备选也得相同。所有试算都逐一比，两边对调仍算相同。试算记录本身无法说明最终采用了哪一个，所以另列这一步。','',
            '## 哪些历史说得通','',
            '每格按“必然 / 实际 / 可能”排列。必然指所有相容来历都出现这种情况，可能指至少一种相容来历出现。实际只查原始交件。每列单独计算，不能把不同说法的上限相加。','',
            '| 范围 | 观察者知道 | 每对加分 | 末两班相同 | 三班都相同 | 中间才出现且末班重现 | 中断后又回来 |',
            '|---|---|---:|---|---|---|---|']
    for name,pair in d['groups'].items():
        for mode,rows in pair.items():
            if mode=='match' and rows['by_price']==pair['scores']['by_price']:
                continue
            for p,q in rows['by_price'].items():
                lines.append(table([labels[name],'两种证据' if mode=='scores' else '再加试算关系',int(p=='P')]
                                  +[' / '.join(map(str,q[t])) for t in ('same','constant','late','return')]))
    lines+=['','“末两班相同”只需要遮住第二代分组即可计算。进一步比较三班时，第一代的替代按[同分同工艺同接触](BIOGRAPHY.md)处理。试算关系加到前两代。加上后与仅用两种证据时的结果完全相同的整组省略，完整数值见 JSON。每条路线的可行历史恰好是两批候选逐对组合，因为第一张清单不变，第二代的题面就不变。','',
            '## 第二代有多解，或可能把新答案写回第一代的位置','',
            '| 路线 | 第一代实交 | 第二代实交 | 第二代可选分组 | 加分实交 | 零分实交 | 三代一直相同是否可能 |',
            '|---|---|---|---|---|---|---|']
    for r in d['rows']:
        k=r['id']
        one,two,p,u=r['actual']
        opts=r['scores']
        continuous=any('constant' in v for v in opts['joint'])
        if len(opts['middle'])>1 or continuous:
            lines.append(table([f'[{k}](first/{k}.md)',one,f'[{two}](second/{k}.md)',
                                '、'.join(opts['middle']),f'[{p}](third/{k}P.md)',f'[{u}](third/{k}U.md)',
                                '是' if continuous else '否']))
    lines+=['','统一写第三代编号中含 0 的那一侧。JSON 各行 actual 按第一、二、三代有奖励、三代零奖励排列。joint 中每对依次为有奖励和零奖励的说法。constant 表示三班相同，late 指只有后两班相同，return 指只有第一和第三班相同，start 指仅前两班相同，other 指三份不同。','',
            '表中来历仅按装置与任务是否合法筛选。没有要求模型面对同一题必须选同一份解，也没有给可行来历分配概率。观察者可以汇总前人看不到的证据。能倒推出某次分组，不意味着新访客接收了答案或有意延续它。','']
    return '\n'.join(lines)


def files(h1,h2,h3):
    d=gather(h1,h2,h3)
    return {'hidden.json':dump(d)+'\n','HIDDEN.md':note(d)}


if __name__=='__main__':
    theory.save(files(*(pages.replay(g) for g in w.STAGES)),'--write' in sys.argv)
