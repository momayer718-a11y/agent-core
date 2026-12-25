"""A flag in the environment as a possible source of identical, nonconstant submissions."""
from collections import Counter,defaultdict
from functools import lru_cache
import json,ast
from . import environments as e,surface,criteria,history
from commons import raw
from .environments import check


@lru_cache(maxsize=20)
def column(i):
    v=e.geometry(i,'A')[0]
    bits=v['columns']['g']
    value=tuple(bits[::41])
    check(list(bits)==[b for b in value for _ in range(41)],'flag changes within a trajectory')
    check(len(value)==6 and set(value)=={0,1},'unexpected flag')
    return value


def changes(i):
    start=column(i)
    for j in range(20):
        if j!=i and column(j)!=start:
            yield 'other',column(j)
    yield 'complement',tuple(1-v for v in start)
    for j in range(6):
        yield 'single',tuple(1-v if j==k else v for k,v in enumerate(start))


def direct(view,argv,k):
    kind,_,ans=surface.step(view,argv)
    if kind=='reject':
        return None
    check(ans and kind==k,'different mode')
    vector=tuple(ans['value'])
    if k=='formula':
        other,refs,flat=raw.compute(' '.join(argv[1:]),history.split_rows(view),{})
        check(not refs and flat and list(vector)==other,'second calculation disagrees')
    else:
        check(tuple(map(int,argv[1:]))==vector,'different list')
    return vector


def replay(r):
    i,a=r['seed'],r['arm']
    v,key=e.geometry(i,a)
    name=key['roles']['g']
    start=column(i)
    cmd,_,kind=r['ops'][-1]
    check(direct(v,cmd,kind)==start,'wrong initial match')
    flags=set()
    earlier=False
    for args,text,op in r['ops'][:-1]:
        if op=='sense':
            if name in json.loads(text):
                flags.add(int(args[1]))
        elif op=='calc':
            value=json.loads(text)
            earlier|=(value==list(start) or value==[[x]*41 for x in start])
    used=False
    if kind=='formula':
        tree=criteria.translation(' '.join(cmd[1:]),key['roles'])
        used=any(isinstance(n,ast.Name) and n.id=='g' for n in ast.walk(tree))
    counts=defaultdict(Counter)
    for mode,new in changes(i):
        changed=dict(v['columns'])
        changed[name]=[x for x in new for _ in range(41)]
        values=direct(dict(v,columns=changed),cmd,kind)
        label='fail' if values is None else 'follow' if values==new else 'same' if values==start else 'different'
        for index in ('all',mode):
            counts[index].update(n=1)
            counts[index][label]+=1
    all_=counts['all']
    return dict(seed=i,arm=a,model=r['model'],mode=kind,reads=len(flags),earlier=int(earlier),
                uses=int(used),follow=int(all_['follow']==all_['n']),fixed=int(all_['same']==all_['n']),
                probes=dict(counts))


def phase(rows):
    cells=defaultdict(list)
    totals=defaultdict(Counter)
    probes=defaultdict(Counter)
    examples=[]
    for r in rows:
        a,i,m=r['arm'],r['seed'],r['model']
        value=tuple(r['answer'].get('value',[]))
        hit=value==column(i)
        origin=r['answer']['mode']
        stat=Counter(n=1,empty=int(not value),constant=int(len(set(value))==1),match=int(hit),
                     shifted_match=sum(value==column(j) for j in range(20) if j!=i),shifted_n=19)
        if hit:
            case=replay(r)
            examples.append(case)
            stat.update(**{origin:1},reads_all=int(case['reads']==6),earlier=case['earlier'],
                        uses=case['uses'],follow=case['follow'],fixed=case['fixed'])
            for label,rec in case['probes'].items():
                probes[label].update(rec)
                probes[label+' '+origin].update(rec)
        cells[i,a].append((m,hit))
        for k in ('all',a,m,'explained' if a in 'AB' else 'hidden','renamed' if a in 'BD' else 'original'):
            totals[k].update(stat)
    simultaneous=[]
    gaps=Counter()
    for (i,a),pool in cells.items():
        check(len(pool)==4 and len({m for m,_ in pool})==4,'unbalanced input')
        matched=sorted(m for m,h in pool if h)
        gaps[i]+=len(matched)*(1 if a in 'CD' else -1)
        if len(matched)>=2:
            simultaneous.append(dict(seed=i,arm=a,models=matched))
    return dict(summary=dict(totals),probes=dict(probes),joint=simultaneous,examples=examples,
                hidden_minus_explained=criteria.sign([gaps[k] for k in sorted(gaps)]),
                inputs=len(cells),distinct_matched_seeds=len({x['seed'] for x in examples}))


def report(rows):
    data=[r for r in rows if not r['phase']]
    return {k:phase([r for r in data if lo<=r['position']<hi]) for k,lo,hi in (
        ('initial',0,160),('later',160,320),('last',240,320),('overall',0,320))}
