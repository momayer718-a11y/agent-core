"""What could a calibrated observer recover by sending a copy down two routes?
No visitor is given either the decoder or a second descendant. This is an apparatus check.
"""
from collections import Counter
from itertools import combinations,permutations,product
from . import metrics as m,world as w,verify,surface
from .surface import require,dump


def keys(routes,actions):
    result=[(c,routes[j][c]) for j,c in actions]
    return [len(set(x)) for x in zip(*result,strict=True)]+[len(set(result))]


def triples():
    actions=sorted(m.winners(1))
    rows={j:sorted(c for i,c in actions if i==j) for j in sorted(m.groups(1))}
    require(len(rows)==4 and all(len(v)==3 for v in rows.values()),'wrong winners')
    require(all(len(set(x)&set(y))==1 for x,y in combinations(rows.values(),2)),'shared pair')
    options={j:[dict(zip(v,p,strict=True)) for p in permutations(v) if
                all(i!=k for i,k in zip(v,p,strict=True))] for j,v in rows.items()}
    count=0
    for q in product(*options.values()):
        require(keys(dict(zip(rows,q,strict=True)),actions)==[6,6,12],'non-invertible rivals')
        count+=1
    return rows,count


def emissions(b,k,acts):
    return [w.transmit(b,a,k) for a in acts]


def check_seed(b,actions):
    # Same third-generation clock for either possible downstream condition.
    skies=[w.sky(b,3,i) for i in w.STATES]
    panels=[surface.show(v) for v in skies]
    require(len(set(panels))==5 and panels[3]==panels[6] and panels[4]==panels[5],
            'wrong panel classes')
    good=[t for t in w.ALL if len(set((p,v['dust'][t])
           for p,v in zip(panels,skies,strict=True)))==7]
    require(len(good)>0,'need more than one preview')
    t=min(good,key=lambda x:(len(verify.paths()[x]),x))
    word=verify.paths()[t]
    decoded=[(p,surface.evaluate(v,word)['score']) for p,v in zip(panels,skies,strict=True)]
    require(len(set(decoded))==7,'non-injective preview')
    def capacity(arms,obs,domain=actions):
        return len({tuple(obs[w.transmit(b,a,k)] for k in arms) for a in domain})
    for name in ('K','D','KD'):
        require(capacity(name,decoded)==(12 if name=='KD' else 6),'incorrect capacity')
    return dict(seed=b,on_sight=capacity('KD',panels),with_preview=capacity('KD',decoded),
                candidates=len(good),preview=word,instant=t,
                outputs=[q[1] for q in decoded],pair_KS=capacity('KS',decoded),
                pair_KD_unrestricted=capacity('KD',decoded,w.ACTIONS),
                connections=[dict(row=j,c=c,K=w.transmit(b,(j,c),'K'),D=w.transmit(b,(j,c),'D'))
                             for j,c in actions])


def report():
    rows,n=triples()
    checks=[check_seed(seed,sorted(m.winners(1))) for seed in range(1,37)]
    return dict(triples=rows,possible=n,summary={k:dict(Counter(r[k] for r in checks))
                for k in ('on_sight','with_preview','candidates','pair_KS','pair_KD_unrestricted')},
                seeds=checks)


if __name__=='__main__':
    print(dump(report()))
