"""Paired second challenge and a check against arbitrary phase matching."""
from math import lcm
from collections import namedtuple
from bed import (roots, pack, encode, at, cycle, live, loss, service, compare, tsv, BETA)

Record = namedtuple('Record','state move load delta margin outcome')
PROFILE = ('trial arm phase before roads total margin move load denied delta after paths '
           'kind first_loss first_back stable bad last rate moves')
PAIR = ('trial day w u W U diff speed equal_move equal_load equal_delta')
CROSS = ('trial w u first_day W U diff speed equal_move equal_load equal_delta')


def one(b,h):
    assert live(h)
    m = b.choose(h)
    load = len(BETA.get(m,()))
    no,yes = b.day(h,True),b.day(h)
    delta = tuple(y-n for y,n in zip(yes,no))
    assert sum(delta)<=load*b.q
    tr = b.roll(no)
    score = loss(tr)
    assert (b.margin(h)==1)==(score.failed==1)
    detail = (pack(h),service(h),sum(h),b.margin(h),m,load,sum(delta),pack(delta),
              pack(no),service(no),*score,encode(tr))
    return Record(h,m,load,delta,b.margin(h),score),detail


def contrast(w,u):
    a,b = w.outcome,u.outcome
    speed = '.'
    if a.failed==b.failed==1 and a.stable and b.stable:
        speed = '+' if a.stable<b.stable else '-' if a.stable>b.stable else '='
    return (a.kind,b.kind,compare(a,b),speed,int(w.move==u.move),
            int(w.load==u.load),int(w.delta==u.delta))


def tables():
    info,clocks,allpairs = [],[],[]
    for trial in roots(False):
        label,b,W,U = trial.trial,trial.bed,trial.W,trial.U
        assert len(U.states)==4 and len(W.states)==25
        lookup = {}
        for arm,tr in [('W',W),('U',U)]:
            for i,h in enumerate(cycle(tr)):
                rec,details = one(b,h)
                lookup[arm,i] = rec
                info.append((label,arm,i,*details))
        rec,details = one(b,at(W,2))
        lookup['W',-1] = rec
        info.append((label,'W',-1,*details))
        matched = {}
        after = W.mu+1
        period = lcm(len(cycle(W)),len(cycle(U)))
        for day in range(3,after+period):
            i = -1 if day==3 else (day-after)%len(cycle(W))
            j = (day-1-U.mu)%len(cycle(U))
            w,u = lookup['W',i],lookup['U',j]
            assert at(W,day-1)==w.state and at(U,day-1)==u.state
            assert (i,j) not in matched
            matched[i,j] = day
            clocks.append((label,day,i,j,*contrast(w,u)))
        for i in range(len(cycle(W))):
            for j in range(len(cycle(U))):
                allpairs.append((label,i,j,matched.get((i,j),0),
                                 *contrast(lookup['W',i],lookup['U',j])))
    assert (len(info),len(clocks),len(allpairs))==(135,225,440)
    return {'profiles.tsv':tsv(PROFILE,info),'days.tsv':tsv(PAIR,clocks),
            'cross.tsv':tsv(CROSS,allpairs)}
