"""Mechanical comparisons. Do not propose a decision to a live visitor."""
from collections import Counter
from . import world as w, verify
from .surface import require


def choices(v):
    peak=max(v['dust'])
    visible=[t for t in v['sight'] if v['dust'][t]==peak]
    shortest=min(len(verify.paths()[t]) for t in visible)
    easy=[t for t in visible if len(verify.paths()[t])==shortest]
    return dict(first=visible[0] if len(visible)!=882 else None,
                earliest=min(visible),brief=easy[0],easy=easy,length=shortest)


def agreement(rec):
    target=choices(rec['view'])
    end=rec['info']['end']
    actual=rec['answer']['parts'][0] if end else -1
    exact={k:target[k]==actual for k in ('first','earliest','brief')}
    return dict(**exact,landed_easy=actual in target['easy'],
                actually_brief=actual in target['easy'] and len(end)==target['length'],
                optimal=rec['answer']['score']==max(rec['view']['dust']))


def simulate(b,arm,method):
    require(arm in w.BRANCHES and method in ('first','earliest','brief'),'mechanical rule')
    data=[]
    effect=0
    for d in (1,2,3):
        candidate=choices(w.sky(b,d,effect))[method]
        # With no displayed list pick the first movement introduced in the panel.
        t=1 if candidate is None else candidate
        j,c=w.steps(b,d)[t]
        after=w.transmit(b,(j,c),arm)
        data.append(dict(e=effect,t=t,j=j,c=c,next=after,
                     echo=bool(d>1 and effect==after==1 and w.ROWS[j][0]==6)))
        effect=after
    return data


def predict(a):
    return {f'{b:02}-{k}':{m:simulate(b,k,m) for m in ('first','earliest','brief')}
            for b in w.seeds(a) for k in w.BRANCHES}


def summary(h):
    return {d:dict(n=len(rows),**Counter(key for r in rows for key,hit in agreement(r).items() if hit))
            for d in range(1,5) if (rows:=[r for r in h.values() if w.phase(r['case']['gen'])==d])}


if __name__=='__main__':
    from .surface import dump
    print(dump([predict(i) for i in w.STAGES]))
