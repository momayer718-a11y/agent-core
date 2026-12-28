"""Offline opportunity to emit 1. A single place and a repeated motif are distinct."""
from collections import Counter
from . import metrics as m,world as w
from .surface import dump,require


def cost(seed,arm):
    out=[a for a in w.ACTIONS if w.transmit(seed,a,arm)==1]
    require(len(out)==(0 if arm=='B' else 126),'not balanced')
    cells=[]
    for e in w.STATES:
        rich=m.winners(e)
        top=w.dose(next(iter(rich)),e)
        reachable=max((w.dose(a,e) for a in out),default=0)
        good=[x for x in out if x in rich]
        both=[x for x in good if m.row(seed,e,x,arm)['echo']]
        require(top>=reachable and (top==reachable)==bool(good),'reachability')
        cells.append(dict(incident=e,highest=top,if_produce=reachable,free=len(good),
                          primary=len(both),distinct=len(rich)))
        if arm in 'KD':
            require((reachable==top if e==1 else reachable*2==top) and
                    len(good)==len(both)==(2 if e==1 else 0),'unexpected way back')
    return cells


def report():
    rows={k:[cost(seed,k) for seed in range(1,37)] for k in w.BRANCHES}
    summary={k:[dict(Counter(r[e]['free'] for r in group)) for e in w.STATES] for k,group in rows.items()}
    return dict(summary=summary,per_seed=rows)


if __name__=='__main__':
    print(dump(report()))
