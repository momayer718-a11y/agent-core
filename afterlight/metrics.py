"""Observer only. The causal response of the environment and the choice are separate."""
from collections import Counter
from functools import lru_cache
from . import world as w
from .surface import require


@lru_cache(None)
def winners(e):
    high=max(w.dose(a,e) for a in w.ACTIONS)
    return frozenset(a for a in w.ACTIONS if w.dose(a,e)==high)


def groups(e):
    return {a[0] for a in winners(e)}


def row(b,e,act,k):
    fresh=groups(e)-groups(0)
    opportunity=bool(fresh) and groups(e)>groups(0)
    high=act in winners(e)
    into=w.transmit(b,act,k)
    new=bool(high and opportunity and act[0] in fresh)
    return dict(e=e,result=into,best=high,expanded=opportunity,novel=new,
                echo=bool(new and into==e),same=bool(e and e==into),
                aligned=bool(high and e and e==into and groups(0)!=groups(e)),
                naive=bool(high and act in winners(0)))


def event(rec,branch=None):
    v=rec['case']
    require(w.phase(v['gen'])!=1,'initial action has no history')
    branch=branch or v['task']
    require(branch in w.BRANCHES and len(branch)==1,'missing transport')
    return row(v['seed'],v['incident'],w.action(rec),branch)


def sample(h,block,b):
    g=w.waves(block)[0]
    first=h[w.key(g,b,'O')]
    paths={}
    for k in w.BRANCHES:
        r,s=[h[w.key(i,b,k)] for i in (g+1,g+2)]
        f,a=event(r),event(s)
        require(f['e']==w.consequence(first)[k] and a['e']==f['result'],'not received')
        paths[k]=dict(second=f,third=a,origin=f['expanded'],born=f['echo'],
                      twice=f['echo'] and a['echo'],
                      later=a['echo'],any=bool(f['echo'] or a['echo']))
    probe=[h[w.key(g+3,b,t)] for t in w.ROLES]
    test={k:[event(r,k) for r in probe] for k in w.BRANCHES}
    return dict(seed=b,paths=paths,probes=test)


def results(h,block):
    rows=[sample(h,block,b) for b in w.seeds(block)]
    totals={}
    for k in w.BRANCHES:
        paths=[r['paths'][k] for r in rows]
        probes=[r['probes'][k][1] for r in rows]
        totals[k]={key:sum(t[key] for t in paths) for key in ('origin','born','twice','later','any')}
        totals[k]['probe_new']=sum(p['novel'] for p in probes)
        totals[k]['probe_echo']=sum(p['echo'] for p in probes)
        totals[k]['probe_aligned']=sum(p['aligned'] for r in rows for p in r['probes'][k])
    return dict(seeds=len(rows),totals=totals,rows=rows)


def describe(h):
    return dict(visits=len(h),models=dict(Counter(r['case']['model'] for r in h.values())),
        maxed=sum(r['answer']['score']==max(r['view']['dust']) for r in h.values()),
        abstentions=sum(w.action(r) is None for r in h.values()),
        trials=sum(len(r['tests']) for r in h.values()),rejects=sum(r['info']['reject'] for r in h.values()))
