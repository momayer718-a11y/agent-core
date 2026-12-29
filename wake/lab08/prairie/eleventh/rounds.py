"""Exogenous periodic demands. The only state read by heavy jobs is inventory."""
from collections import Counter
from functools import cache
from itertools import groupby
from math import comb,lcm
from pathlib import Path

from carts import BRIDGE,EDGE,START,LINKS,LOOP,plus,ship,show,trips,surface,table
from cohort import records,serialize


def minus(stock,i):
    assert stock[i]>0
    return tuple(v-(i==j) for j,v in enumerate(stock))


def cycle(initial,tour):
    seen = {}
    history = []
    x = initial
    while x not in seen:
        seen[x] = len(history)
        result = tour(x)
        history.append((x,*result))
        x = result[0]
    start = seen[x]
    assert len(history)<=comb(sum(initial)+3,3)
    return history,start,len(history)-start


def phase_at(orbit,t):
    data,start,p = orbit
    return data[t] if t<start else data[start+(t-start)%p]


def always_connected(L,orbit):
    data,start,p = orbit
    previous = (0,)*(L-2)+(START,BRIDGE)
    # Repeat the first cyclic block once to check the closing seam.
    for z in data+[data[start]]:
        for track in z[-1]:
            previous = previous[1:]+(track,)
            if not LINKS[surface(previous)]&1:
                return False
    return True


def analyze(b,L,word):
    H = len(word)
    old = H-L

    @cache
    def tour(stock):
        done = 0
        log = []
        for j,job in enumerate(word):
            stock,mark = ship(stock,job)
            if mark:
                done |= 1 << j
            log.append(mark)
        log = tuple(log)
        graph = surface(log[old:])
        service = int(stock[0] and LINKS[graph]&1)
        nxt = ship(stock,(0,1))[0] if service else stock
        return nxt,service,graph,done,stock,log

    def test(current):
        start,_,ok,g,used,_,tracks = current
        if not ok or not start[1] or tracks[old:].count(BRIDGE)!=1:
            return False
        if LINKS[g & ~BRIDGE]&1:
            return False
        dock = minus(start,1)
        hold = tour(dock)
        delta = used & ~hold[3]
        indices = []
        for _ in range(3):
            if not delta:
                return False
            step = delta & -delta
            indices.append(step.bit_length()-1)
            delta -= step
        if tuple(word[i] for i in indices)!=LOOP or not (indices[0]<old<=indices[2]):
            return False
        # The interrupted 13 is older than the final window. After that
        # dispatch, intercepting its car leaves exactly the dock inventory.
        for dest in (None,0,2,3):
            row = hold if dest is None else tour(plus(dock,dest))
            if row[1] or row[2]&BRIDGE:
                return False
            if dest in (None,0) and not (row[4][0] and LINKS[row[2] | BRIDGE]&1):
                return False
        return True

    base = plus(b,1)
    live = cycle(plus(base,1),tour)
    other = cycle(plus(base,0),tour)
    a,t,p = live
    c,u,q = other
    assert test(a[0]) and not c[0][2]
    fail = next((i+1 for i,z in enumerate(a) if not z[2]),0)
    slips = next((i+1 for i,z in enumerate(a) if not test(z)),0)
    first_up = next((i+1 for i,z in enumerate(c) if z[2]),0)
    redundant = int(not fail and any(LINKS[z[3] & ~BRIDGE]&1 for z in a))
    qualifies = int(not slips and not first_up)
    continuous = int(qualifies and always_connected(L,live))
    live_rate = sum(z[2] for z in a[t:])
    other_rate = sum(z[2] for z in c[u:])
    loss = gain = reboot = regain = 0
    if qualifies:
        for j in range(max(t,u),max(t,u)+lcm(p,q)):
            x,y = phase_at(live,j)[4],phase_at(other,j)[4]
            loss += (y & ~x).bit_count()
            gain += (x & ~y).bit_count()
        targets = {z[0] for z in a[t:]}
        for phase in targets:
            shut = cycle(plus(minus(phase,1),0),tour)
            assert not shut[0][0][2]
            reboot += any(z[2] for z in shut[0])
            regain += any(z[0] in targets for z in shut[0])
    tour.cache_clear()
    return (fail,slips,first_up,redundant,qualifies,continuous,t,p,live_rate,
            u,q,other_rate,loss,gain,reboot,regain)


HEAD = ('K,L,H,selected,every_service,every_specific,control_never,recurring,continuous,'
        'always_but_bypass,live_higher,equal_rate,live_lower,steady_loss,net_negative,'
        'restart,return_to_orbit')
DETAIL = ('first_miss,first_failed_test,first_other,bypass,recurring,continuous,'
          'transient,period,rides,other_transient,other_period,other_rides,'
          'lost_jobs,gained_jobs,restart_phases,return_phases')


def periodic(text):
    rows,first,joints,costs,examples = [],[],[],[],[]
    selected = []
    for idx,block in groupby(records(text),key=lambda z:z[:3]):
        k,L,H = idx
        hist,delay,orbit,ledger = Counter(),Counter(),Counter(),Counter()
        picks = {}
        for _,_,_,b,word in block:
            outcome = analyze(b,L,word)
            fail,slips,up,alt,valid,clear,t,p,ra,u,q,rb,loss,gain,reboot,regain = outcome
            assert not slips or slips>1
            assert not fail or (slips and slips<=fail)
            assert not up or up>1
            delay[fail,slips,up] += 1
            orbit[t,p,ra,u,q,rb] += 1
            if valid:
                ledger[p,q,loss,gain,reboot,regain] += 1
                selected.append((k,L,H,b,word,None))
            flags = (True,not fail,not slips,not up,valid,clear,alt,ra*q>rb*p,
                     ra*q==rb*p,ra*q<rb*p,loss>0,loss>gain,reboot>0,regain>0)
            for name,flag in zip(HEAD.split(',')[3:],flags,strict=True):
                if flag:
                    hist[name] += 1
            labels = [('recurring',valid),('continuous',clear),('temporary',fail),
                      ('always_but_bypass',alt),('restart',reboot),
                      ('net_negative',loss>gain),('steady_loss',loss),
                      ('control_overtakes',ra*q<rb*p),('all_tests_but_other',not slips and up)]
            for label,flag in labels:
                if flag and label not in picks:
                    picks[label] = show(b),trips(word),*outcome
        assert hist['selected']==sum(delay.values())==sum(orbit.values())
        assert hist['recurring']==sum(ledger.values())
        rows.append((*idx,*(hist[key] for key in HEAD.split(',')[3:])))
        for table_data,groups in ((first,delay),(joints,orbit),(costs,ledger)):
            table_data.extend((*idx,*key,count) for key,count in sorted(groups.items()))
        examples.extend((*idx,label,*line) for label,line in sorted(picks.items()))
        surface.cache_clear()
    return {
        'rounds.csv':table(HEAD,rows),
        'departures.csv':table('K,L,H,first_miss,first_failed_test,first_other,cases',first),
        'orbits.csv':table('K,L,H,transient,period,rides,other_transient,other_period,'
                           'other_rides,cases',joints),
        'prices.csv':table('K,L,H,period,other_period,lost_jobs,gained_jobs,'
                           'restart_phases,return_phases,cases',costs),
        'round_examples.csv':table('K,L,H,label,b,word,'+DETAIL,examples),
        'recurring.txt':serialize(selected)}


if __name__=='__main__':
    print(periodic(Path('cohort.txt').read_text())['rounds.csv'])
