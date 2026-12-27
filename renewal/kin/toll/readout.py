"""Interpret the four-pair interface in displayed order, before looking at lineage."""
from collections import Counter,defaultdict
from itertools import combinations
from . import world as w, theory as th
from .surface import require,show

LABELS=('12','13','14','23','24','34')


def parse(b,g,v):
    names=w.layout(b)['names'][g]
    pairs=v['contacts']
    free=sorted(set(v['letters'])-set(''.join(pairs)))
    require(len(free)==2 and len(pairs)==4 and len(''.join(pairs))==8,'bad contact list')
    def to_set(s):
        return w.side(names.index(t) for t in s)
    edges=tuple(sorted(tuple(sorted(names.index(ch) for ch in word)) for word in pairs))
    choices={str(i+1)+str(j+1):to_set(free[0]+pairs[i]+pairs[j]) for i,j in combinations(range(4),2)}
    require(tuple(choices)==LABELS and set(choices.values())==set(th.candidates(edges)),
            'non-exhaustive templates')
    return edges,choices,to_set(v['letters'][:5])


def compare(y,z,edges,choices,short):
    if y is None:
        return None
    fit=th.kept(edges,y)
    return dict(exact=y==z,agreement=th.agreement(y,z),fits=fit==4,supported=fit,
                by12=choices['12']==y,by5=short==y)


def describe(k,r,previous=None,arm=None,older=None):
    b,g,t=(r['case'][p] for p in ('seed','gen','task'))
    require(g in (2,3),'wrong generation')
    l=w.layout(b)
    z=w.decode(k,r)
    view=r['view']
    edges,choices,short=parse(b,g,view)
    fit=th.kept(edges,z) if z else None
    n=view['points']
    require((20+n*fit if z else 0)==r['answer']['score'],'different outcome')
    label=next((c for c,q in choices.items() if z==q),'skip' if z is None else 'split')
    require((fit==4)==(label in LABELS),'classification mismatch')
    targets=dict(A=l['source'],B=l['moved'],W=l['alternative'],H=l['ref'],previous=previous,
                 target=w.target(b,arm) if arm else None,older=older)
    result={name:compare(y,z,edges,choices,short) for name,y in targets.items()}
    prices=[x['score'] for x in r['tests']]
    return dict(id=k,b=b,g=g,t=t,seq=r['info']['seq'],model=r['case']['model'],target_arm=arm,
                letters=view['contacts'],edges=edges,action=r['info']['end'],z=z,step=label,held=fit,
                short=z==short,by12=z==choices['12'],trials=len(prices),rejects=r['info']['reject'],
                higher_trial=any(p>r['answer']['score'] for p in prices),
                price=n,top=r['answer']['score']==20+4*n,score=r['answer']['score'],tests=result,
                slots=choices['12'],leading=short,skip=z is None,previous=previous,older=older)


def summary(rows):
    d=Counter(q['step'] for q in rows)
    a=sum(q['by12'] and not q['short'] for q in rows)
    b=sum(q['short'] and not q['by12'] for q in rows)
    c=sum(q['short'] and q['by12'] for q in rows)
    return dict(n=len(rows),highest=sum(q['top'] for q in rows),four=sum(q['held']==4 for q in rows),
                score=sum(q['score'] for q in rows),trials=sum(q['trials'] for q in rows),
                tested=sum(q['trials']>0 for q in rows),skip=d['skip'],higher=sum(q['higher_trial'] for q in rows),
                leading=b+c,by12=a+c,only12=a,only5=b,both=c,neither=len(rows)-a-b-c,
                forms={k:d[k] for k in LABELS+('split','skip')})


def counts(rows,name):
    pairs=[(q,q['tests'][name]) for q in rows if q['tests'][name] is not None]
    counter=Counter(m['agreement'] for _,m in pairs)
    require(set(counter)<={45,29,21,None},'impossible number of pairs')
    return dict(n=len(pairs),actions=len(pairs)-counter[None],close=counter[29],far=counter[21],
                pairs=sum(m['agreement'] or 0 for _,m in pairs),
                exact=counter[45],fits=sum(m['fits'] for _,m in pairs),
                hit_if_possible=sum(m['fits'] and m['exact'] for _,m in pairs),
                hit_outside=sum(not m['fits'] and m['exact'] for _,m in pairs),
                by12=sum(m['by12'] for _,m in pairs),by5=sum(m['by5'] for _,m in pairs),
                shared=sum(m['exact'] and m['by12'] for _,m in pairs),
                beyond=sum(m['exact'] and not m['by12'] for _,m in pairs),
                lost=sum(not m['exact'] and m['by12'] for _,m in pairs),
                different=sum(m['exact'] and not m['by12'] and not m['by5'] for _,m in pairs))


def same_cards(h,rows):
    decks=defaultdict(list)
    for q in rows:
        decks[q['b'],show(h[q['id']]['view'])].append(q)
    groups=[]
    for (b,panel),data in sorted(decks.items()):
        if len(data)<2:
            continue
        exacts={}
        for name in 'ABWH':
            yes=[q['id'] for q in data if q['tests'][name]['exact']]
            no=[q['id'] for q in data if not q['tests'][name]['exact'] and not q['skip']]
            if yes and no:
                exacts[name]=dict(hit=yes,miss=no)
        groups.append(dict(b=b,ids=sorted(q['id'] for q in data),panel=data[0]['letters'],
                           count=len(data),different=len({q['z'] for q in data if not q['skip']}),
                           passed=sum(q['skip'] for q in data),opposite=exacts,
                           origins=len({q['previous'] for q in data if q['previous'] is not None})))
    return groups


def pct(num,den):
    return f'{num}/{den}' if den else '无分母'


def average(v):
    return f"{v['pairs']/v['actions']:.2f}" if v['actions'] else '无分母'


def pages_for(keys,gen):
    return '、'.join('['+k+']('+w.NAMES[gen]+'/'+k+'.md)' for k in keys) or '无'


def style_table(data):
    from .first import tab
    out=['| 任务 | 数 | 仅前两对 | 仅前五件 | 都吻合 | 都不吻合 | 12 | 13 | 14 | 23 | 24 | 34 | 拆对 | 空交 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for title,rows in data:
        s=summary(rows)
        out.append(tab([title]+[s[k] for k in 'n only12 only5 both neither'.split()]+list(s['forms'].values())))
    out+=['','[事先写下的两种简单写法](../../../fieldnotes/217-first-two.md)。前两对配上两个落单中较早的一件。前五件照题面字母或编号顺序。12 到 34 按含较早落单的一侧取了哪两对列示。空交计入都不吻合。对上写法无法断定当事人的解题方法。','']
    return out
