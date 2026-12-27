"""Independently recalculate optima, map anonymous transfers, and validate all incoming visits."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
import json
from . import pages,world as w,check,surface
from .surface import require,dump


def groups(ids):
    return (ids[0]+''.join(q) for q in combinations(ids[1:],4))


def contacts(chips):
    return {frozenset(item) for item in chips}


def separate(ref,v):
    options=[]
    for subset in groups(v['letters']):
        for mode in (v.get('order') or ' '):
            text=(subset+' '+mode).strip()
            x=surface.evaluate(v,text)
            y=check.independent(text,v)
            require(y==dict(**x,expr=text),'cannot reproduce score')
            options.append(y)
    return options


def optima(k):
    c=k['task'][0]
    v=k['view']
    variants=separate(k,v)
    high=max(z['score'] for z in variants)
    winners=[z for z in variants if z['score']==high]
    want={'O':(96,6),'K':(96,6),'E':(94,7),'P':(94,1),'C':(94,1),'F':(94,2),'R':(94,1)}
    require((high,len(winners))==want[c],'bad optimum '+k['id'])
    b=k['seed']
    true=set(w.displayed(b,1,w.target(b,k['task'][1])))
    answer=[r for r in variants if set(r['picks'][0]) in (true,set(v['letters'])-true)]
    require(len(answer)==(2 if v['options'] else 1) and max(r['score'] for r in answer)==94,
            'unexpected target')
    if v['reference']:
        for mode in v['order'] or ' ':
            result=check.independent((v['reference']+' '+mode).strip(),v)
            require(result['parts'][:2]==[14,v['premium']],'unavailable work order')
    return len(variants)


@lru_cache(None)
def design():
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','schedule drift')
    require(w.MAX==738 and w.SIZE=={1:252,2:342,3:144},'counts')
    old=json.loads(w.SOURCE.read_text())
    seen=[]
    for r in old['witness']:
        path=w.SOURCE.parent/'live'/(r['id']+'.md')
        code=json.loads(path.read_text().split('```json\n')[-1].split('\n```')[0])['end']
        sizes=sorted(Counter(code.replace(' ','').upper()).values(),reverse=True)
        require(sizes==[t for t in r['first'] if t],'wrong historical shape')
        seen.append('0' if r['id'].endswith('A') else '1')
    require(''.join(seen)==old['actual'],'wrong historical family')
    codes=Counter()
    for g in w.STAGES:
        require(len(set(w.order(g)))==len(w.order(g))==w.SIZE[g],'schedule')
        require(Counter(w.model(b,g) for b,t in w.order(g))==
                {m:w.SIZE[g]//9 for m in w.MODELS},'unbalanced assignment')
    for b in w.SEEDS:
        l=w.layout(b)
        require(len({w.model(b,g) for g in w.STAGES})==3,'same model')
        require(sum(((i in l['source'])==(j in l['source']))!=
                    ((i in l['moved'])==(j in l['moved'])) for i,j in w.EDGES)==24,'weak transplant')
        codes[l['ordering'].index(l['mode'])]+=1
        for t in 'OKEPCFR':
            v,z=(w.panel_one(b,t,a) for a in 'AB')
            require(v['matrix']!=z['matrix'] and v|dict(matrix=z['matrix'])==z,'other change')
            require(Counter(sum(v['matrix'],[]))==Counter(sum(z['matrix'],[])),'unbalanced transplant')
            for panel in (v,z):
                require(not any(word in surface.show(panel) for word in
                            ('下一','记忆','上代','历史','上一','将来','传递','延续','接班','后来')),'hint')
    require(codes=={0:9,1:9},'order')
    return sum(map(optima,w.wave(1)))


def verify_incoming(g,prev,links):
    if g==1:
        require(links is None and prev is None,'unexpected input')
        return
    for b,code in w.order(g):
        l=w.layout(b)
        names=l['names'][g]
        marks=links[w.key(b,code)]
        require(len(marks)==4 and len(set(''.join(marks)))==8 and set(''.join(marks))<=set(names),
                'invalid matching')
        z=None
        if g==2 and code[0]=='Z':
            z={'A':l['source'],'B':l['moved'],'H':l['ref'],'X':None,'Y':None}[code[1]]
        else:
            before=prev[w.key(b,code[:2])]
            expr=before['info']['end']
            if expr:
                parts=expr.upper().split()
                if len(parts)==1 or before['view']['options'][parts[1]][0]:
                    z={l['names'][g-1].index(q) for q in parts[0]}
        if z is None:
            raw=l['base' if g==2 else 'exit3']
        else:
            pot={True:[],False:[]}
            for item in l['rotors'][g-1]:
                pot[item in z].append(item)
            raw=[(order[i],order[i+1]) for order in pot.values() for i in (0,2)]
        truth={frozenset((names[i],names[j])) for i,j in raw}
        require(contacts(marks)==truth,'mismatched contacts')


def audit(g,h,strict=True,stores=None):
    prev=None if g==1 else pages.replay(g-1,stores=stores)
    source=w.handover(g,prev) if prev else None
    verify_incoming(g,prev,source)
    issued={q['id']:q for q in w.wave(g,source)}
    require(set(h)<=set(issued) and (len(h)==w.SIZE[g] or not strict),'sample')
    require(sorted(z['info']['seq'] for z in h.values())==list(range(1,len(h)+1)),'sequence')
    for name,r in h.items():
        require(r==w.derive(issued[name],r['info']),'wrong visit')
        v=r['view']
        if g>1:
            require(set(v)=={'task','letters','points','contacts'},'extra field')
            require(sum(check.independent(z,v)['parts']==[4] for z in groups(v['letters']))==6,
                    'unexpected number of matches')
        if g==2 and name.endswith('ZY'):
            require(v==issued[name[:-1]+'X']['view'],'not an identical control')
        if g==3 and name.endswith('U'):
            require(v|dict(points=1)==issued[name[:-1]+'P']['view'],'not a fee-only comparison')
    return dict(n=len(h),trials=sum(len(z['tests']) for z in h.values()))


if __name__=='__main__':
    import sys
    print('examined',design(),'feasible actions')
    for n in range(1,(int(sys.argv[1]) if len(sys.argv)>1 else 3)+1):
        print(audit(n,pages.replay(n)))
