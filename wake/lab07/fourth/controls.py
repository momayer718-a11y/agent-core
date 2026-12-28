"""Read-only interventions. Does not assign visitors or fill missing trials."""
from functools import lru_cache
from itertools import permutations
from basin import (LOADS, POS, SIDES, bare, close, fee, geology,
                   measure, other, play, shape, torque)


def equal_shape(form, off, load, error):
    # Retain each stack including the order of faces. Only its site may change.
    for placement in permutations([x for x in POS if x not in off],len(form)):
        m=sum(2*x*len(stack)-stack.count('1') for x,stack in zip(placement,form))
        if abs(load-m)==error:
            return list(placement)
    return None


def edits(line, off):
    for i,stack in enumerate(line):
        if not stack:
            continue
        v=list(line)
        v[i]=stack[:-1]+str(1-int(stack[-1]))
        yield tuple(v)
        for j in range(8):
            if i!=j and j not in off:
                v=list(line)
                v[i]=stack[:-1]
                v[j]+=stack[-1]
                yield tuple(v)


@lru_cache(None)
def reach(line,off,load):
    # Six rich trips cost at least 36. If none is exact they cost >=42.
    # Thus six are possible iff some exact balance is within five edits.
    seen=set()
    wave={line}
    for k in range(6):
        if any(torque(row)==load for row in wave):
            return k
        if k<5:
            seen.update(wave)
            wave={v for row in wave for v in edits(row,off) if v not in seen}
    return None


def fixed(w,cfg,calls):
    t,log=play(w,cfg['load'],cfg['rich'],calls)
    return dict(score=t['score'],energy=t['energy'],trips=t['trips'],
                refused=[i for i,(_,ok,_,_) in enumerate(log,1) if not ok],
                Q=measure(t['world'],cfg['rich'])['Q'])


def middle(w,rich,load):
    m=measure(w,rich)
    price=m['fees'][load-8]
    return dict(Q=m['Q'],five=m['hits'],cost=price,away=m['away'],
                count_pick=pick(*m['away']), fee_pick=pick(*[-fee(w,s,load) for s in SIDES]),
                to_exact=[reach(tuple(w[s]),tuple(w['off']),load) for s in SIDES])


def pick(l,r):
    return 'L' if l>r else 'R' if l<r else None
