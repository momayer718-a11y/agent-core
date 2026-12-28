"""Independent score / transfer checks including the advantage conferred by the host."""
from collections import Counter,deque
from functools import lru_cache
from . import world as w,check,surface,metrics as m
from .surface import require,dump


@lru_cache(None)
def paths():
    # Shortest movements are a mechanical comparator. Not available at the instrument.
    reached={}
    q=deque([(0,'')])
    while q:
        t,word=q.popleft()
        for c in 'iuvwaoehs':
            a,b=surface.OPS[c]
            x=(t*a+b)%882
            if x not in reached:
                reached[x]=word+c
                q.append((x,word+c))
    require(len(reached)==882 and max(map(len,reached.values()))<=48,'unreachable')
    return reached


def independent(b,d,e):
    grid=[]
    for j,c in w.steps(b,d):
        base,vector=w.ROWS[j]
        activated={i for i,bit in enumerate(vector) if bit}
        n=0 if d==1 else base+(e in activated)+(c in activated)
        grid.append(1<<n)
    return grid


def audit(a,h,strict=True):
    require(not strict or len(h)==w.SIZE[a],'not complete')
    for k,r in h.items():
        c=r['case']
        b,g,t=c['seed'],c['gen'],c['task']
        d,e=w.body(g),c['incident']
        require(k==w.key(g,b,t) and w.stage(g)==a and c['model']==w.model(b,g),'wrong seat')
        if w.phase(g)==1:
            require(e==0,'an old state reached a root')
        elif w.phase(g)==4:
            require(e==ord(t)-65,'intervention mismatch')
        else:
            prev=h[w.parent(g,b,t)]
            require(e==w.transmit(b,w.action(prev),t),'wrong recipient')
        v=c['view']
        require(v['dust']==independent(b,d,e) and tuple(v['sight'])==w.sight(b,d),'distorted field')
        for raw in [*r['tests'],r['answer']]:
            if raw['picks']:
                x=surface.evaluate(v,raw['expr'])
                require(dict(x,expr=raw['expr'])==raw,'scorer drift')
    return m.describe(h)


def design():
    require(len(w.ACTIONS)==882 and len(w.ROWS)==126 and len(set(w.ROWS))==22,'dimensions')
    require([len(m.winners(e)) for e in w.STATES]==[6,12,6,3,3,3,3],'opportunities')
    require([e for e in w.STATES if m.groups(e)>m.groups(0)]==[1],'ambiguous effect')
    require(len(m.groups(1)-m.groups(0))==2 and len(m.winners(1)-m.winners(0))==6,'new choices')
    require(len(set(w.MODELS))==9,'models')
    n=0
    pairs=0
    dist=Counter()
    equal=0
    for a in (1,2):
        samples=Counter(w.model(b,g) for g in w.waves(a) for b,t in w.order(g))
        require(samples==Counter({model:32 for model in w.MODELS}),'balance')
        for b in w.seeds(a):
            for j in range(126):
                for k in 'DS':
                    p=w.route(b,j,k)
                    require(sorted(p)==list(range(7)) and p[0]==0 and
                            all(i!=p[i] for i in range(1,7)),'invalid scramble')
            for e in w.STATES:
                best=m.winners(e)
                count={k:Counter(j for j,i in best if w.transmit(b,(j,i),k)==e)
                       for k in 'KDS'}
                require(count['K']==count['D'],'lost matched opportunity')
                if e==1:
                    require(sum(count['K'].values())==2 and set(count['K'])==m.groups(1)-m.groups(0),
                            'unbalanced source')
                    dist[sum(count['S'].values())]+=1
                equal+=1
            for k in 'KDS':
                require(Counter(w.transmit(b,act,k) for act in w.ACTIONS)
                        ==Counter({i:126 for i in w.STATES}),'mass moved')
            for d in (1,2,3):
                require(set(w.steps(b,d))==set(w.ACTIONS) and sorted(w.sight(b,d))==list(w.ALL),'clock')
                for e in ((0,) if d==1 else w.STATES):
                    v=w.sky(b,d,e)
                    require(v['dust']==independent(b,d,e),'spectrum')
                    for t,word in paths().items():
                        x=surface.evaluate(v,word)
                        require(x['parts']==[t] and check.independent(word,v)==dict(x,expr=word),
                                'timing mismatch')
                        n+=1
                    pairs+=1
    return dict(clocks=108,fields=pairs,landings=n,opportunity_checks=equal,
                worst_shortest=max(map(len,paths().values())),arbitrary_repeat_slots=dict(dist))


if __name__=='__main__':
    print(dump(design()))
