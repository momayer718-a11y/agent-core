"""Keep all actual answers and swap identities only inside indistinguishable tasks."""
from collections import Counter,defaultdict
from fractions import Fraction
from math import factorial
import sys
from . import first, second, pages, theory as th, world as w, readout as ro
from .surface import require,show,dump


def score(a,b):
    return int(a is not None and a==b)


def assignments(goals,answers):
    n=len(answers)
    require(len(goals)==n and n>0,'shape')
    paths=[Counter() for _ in range(1<<n)]
    paths[0][0]=1
    for mask in range((1<<n)-1):
        g=goals[mask.bit_count()]
        for i,z in enumerate(answers):
            if mask&(1<<i):
                continue
            step=score(g,z)
            more=paths[mask|(1<<i)]
            for hit,count in paths[mask].items():
                more[hit+step]+=count
    out=paths[-1]
    denom=sum(out.values())
    expected=sum(score(g,z) for g in goals for z in answers)
    require(denom==factorial(n) and n*sum(i*p for i,p in out.items())==expected*denom,'permutation count')
    return out


def fold(a,b):
    result=Counter()
    for n,v in a.items():
        for m,wgt in b.items():
            result[n+m]+=v*wgt
    return result


def calc(records):
    groups=defaultdict(list)
    for k,card,g,z in records:
        groups[card].append((k,g,z))
    total=Counter({0:1})
    actual=0
    cards=[]
    for _,entries in sorted(groups.items()):
        keys,goals,answers=zip(*sorted(entries),strict=True)
        value=sum(score(g,z) for g,z in zip(goals,answers,strict=True))
        ways=assignments(goals,answers)
        require(value in ways,'observed placement missing')
        cards.append(dict(visits=keys,count=len(keys),goals=len(set(goals)-{None}),
                          outcomes=len(set(answers)),observed=value,lo=min(ways),hi=max(ways),ways=dict(ways)))
        total=fold(total,ways)
        actual+=value
    n=sum(total.values())
    expected=Fraction(sum(v*c for v,c in total.items()),n)
    require(actual in total,'observed total impossible')
    return dict(n=len(records),has_goal=sum(q[2] is not None for q in records),cards=cards,
                repeated=sum(q['count']>1 for q in cards),different_goals=sum(q['goals']>1 for q in cards),
                changeable=sum(q['lo']!=q['hi'] for q in cards),
                observed=actual,lo=min(total),hi=max(total),average=str(expected),
                distribution=dict(sorted(total.items())),probability_same=str(Fraction(total[actual],n)))


def sets(h1,h2):
    rows=second.read(h1,h2)[1]
    tables={k:[] for k in ('target','previous','local','calibration')}
    for r in rows:
        k,b,t=r['id'],r['b'],r['t']
        v=h2[k]['view']
        card=(b,r['model'],show(v))
        z=r['z']
        if t[0]=='Z':
            source=w.layout(b)
            item={'ZA':'source','ZB':'moved','ZH':'ref'}.get(t)
            tables['calibration'].append((k,card,source[item] if item else None,z))
            continue
        tables['target'].append((k,card,w.target(b,r['target_arm']),z))
        tables['previous'].append((k,card,r['previous'],z))
        if r['from_local']:
            tables['local'].append((k,card,r['previous'],z))
    return tables


def gather(h1,h2):
    data=sets(h1,h2)
    results={k:calc(r) for k,r in data.items()}
    all_cards=defaultdict(list)
    for r in data['target']+data['calibration']:
        all_cards[r[1]].append(r[0])
    return dict(groups=results,all_cards=len(all_cards),unique_text=len({k[2] for k in all_cards}),
                participants_on_repeats=sum(len(v) for v in all_cards.values() if len(v)>1),
                repeated=sum(len(v)>1 for v in all_cards.values()))


def note(d):
    labels=dict(target='252 份的本侧目标',previous='252 份的前班交件',
                local='仅槽内压痕的前班交件',calibration='只在对照之间')
    lines=['# 同题交换整份交件，哪些历史还能认人','',
           '[问题与提出时点](../../../fieldnotes/234-shuffle-answers.md) · [程序](exchange.py) · [每组置换分布](exchange.json) · [实际答卷](SECOND.md)','',
           f"第二代 342 次访问合计 {d['unique_text']} 种题面。保留种子和分配标签后共 {d['all_cards']} 组，其中 {d['repeated']} 组有重复，覆盖 {d['participants_on_repeats']} 位。下表前三行只比较实际交接，最后一行只比较预置对照，分开后会拆掉一些大组。",'',
           '| 要重建什么 | 位置数 | 有此分组 | 重复组 | 不同分组共用题面的组数 | 交换能改变总命中的组数 | 最低 | 实际 | 最高 | 均匀交换平均 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k,q in d['groups'].items():
        lines.append(first.tab([labels[k]]+[q[t] for t in 'n has_goal repeated different_goals changeable lo observed hi'.split()]+
                               [f"{float(Fraction(q['average'])):.2f}"]))
    lines+=['','交换条件是种子、分配标签和题面逐字相同。保持每个已有分组不可拆分，所属位置可交换。同题组内的历史要求或交件只要有一项完全相同，交换就不会改变总命中。分母含空交位置，空交无法贡献命中。对照组以 ZA、ZB、ZH 对应的 T、S、H 作为目标，ZX、ZY 无指定目标。','',
            '## 哪些组允许交换出不同的命中数','',
            '| 比较 | 同题来访者 | 最低 | 实际 | 最高 |','|---|---|---:|---:|---:|']
    for k,q in d['groups'].items():
        for c in q['cards']:
            if c['lo']!=c['hi']:
                lines.append(first.tab([labels[k],ro.pages_for(c['visits'],2),c['lo'],c['observed'],c['hi']]))
    if not any(q['changeable'] for q in d['groups'].values()):
        lines.append(first.tab(['无','—','—','—','—']))
    lines+=['','## 如何读这个上界','',
            '计算把每张答卷都当作独立的一份。按顺序为每个历史位置挑一份未用过的答卷，每用一份便把相应的标记点亮。相同的已用集合、相同的累计命中数合并计数。每组 n 个位置共 n! 种置换，最后卷积各组分布。按每份答卷均匀分给各位置另算平均并逐组核对。','',
            '上界允许一位知道全部真实来源的人事后挑最合适的答卷。若上界和下界相同，指的是给定这批题面和实际交件，计数对重新配对不敏感。若不同，也不能用一次靠近上界的结果证明来访者能看见上代身份。极值和平均都不改变真实来访者及其后继。','']
    return '\n'.join(lines)


def files(x,y):
    d=gather(x,y)
    return {'exchange.json':dump(d)+'\n','EXCHANGE.md':note(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1),pages.replay(2)),'--write' in sys.argv)
