"""All origins, destinations, and gaps are drawn independently.
Exact stationary onset weights and geometric waiting times, no horizon cut.
"""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import cache
from itertools import permutations,product

from carts import (POINTS,PAIRS,EDGE,BRIDGE,LINKS,LOOP,backgrounds,ship,plus,
                   surface,show,trips,table)
from exact import solve,ratio


ORDERS = tuple(permutations(POINTS,2))
TRANSFORMS = {}
for order in permutations(POINTS):
    rename = {i:j for j,i in enumerate(order)}
    TRANSFORMS[order] = {0:0,**{EDGE[i,j]:EDGE[rename[i],rename[j]] for i,j in PAIRS}}


@cache
def canonical(stock,trail):
    return min((tuple(stock[i] for i in order),tuple(flip[x] for x in trail))
               for order,flip in TRANSFORMS.items())


def discover(seed,children):
    states = [seed]
    seen = {seed:0}
    actions = []
    for state in states:
        item = children(state)
        actions.append(item)
        for key in item[0]:
            if key not in seen:
                seen[key] = len(states)
                states.append(key)
    return states,actions


def day_options(state):
    # First two counters condition on no light request / one light request.
    stock,trail = state
    before = LINKS[surface(trail)]
    reachable,quiet,active,onsets = Counter(),Counter(),Counter(),Counter()
    for c,j in ORDERS:
        after,mark = ship(stock,(c,j))
        marks = trail[1:]+(mark,)
        graph = surface(marks)
        where = canonical(after,marks)
        quiet[where] += 1
        reachable[where] += 1
        for a,b in ORDERS:
            target = EDGE[a,b]
            if not (after[a] and LINKS[graph]&target):
                active[where] += 1
                continue
            end = ship(after,(a,b))[0]
            moved = canonical(end,marks)
            active[moved] += 1
            reachable[moved] += 1
            # The following labels have no effect on the transitions.
            if (b==j and mark and a!=c and not before&target and graph&EDGE[a,c]
                    and not LINKS[graph & ~mark]&target):
                d, = set(POINTS)-{a,b,c}
                transform = TRANSFORMS[a,b,c,d]
                normalized = tuple(transform[z] for z in marks)
                assert end[b]==2 and normalized[-1]==BRIDGE
                onsets[normalized] += 1
    assert sum(quiet.values())==12 and sum(active.values())==144
    return reachable,quiet,active,onsets


def stationary(states,actions,q):
    n = len(states)
    scale = 144*q
    T = [[12*(q-1)*quiet[z]+active[z] for z in states]
         for _,quiet,active,_ in actions]
    assert all(sum(r)==scale for r in T)
    A = [[scale*(i==j)-T[j][i] for j in range(n)] for i in range(n-1)]
    A.append([1]*n)
    pi = [r[0] for r in solve(A,[[0] for _ in range(n-1)]+[[1]])]
    assert all(x>0 for x in pi)
    assert sum(pi)==1 and sum(w*r[-1] for w,r in zip(pi,T))==pi[-1]*scale
    flux = defaultdict(Fraction)
    for weight,(_,_,_,events) in zip(pi,actions):
        for marks,count in events.items():
            flux[marks] += weight*count/scale
    return pi,flux


def evaluate(start,word,trail=()):
    x = start
    kept = list(trail)
    bits = 0
    for i,job in enumerate(word):
        x,used = ship(x,job)
        kept.append(used)
        bits |= int(bool(used))<<i
    today = tuple(kept[-3:])
    graph = surface(today)
    ready = int(bool(x[0] and LINKS[graph]&1))
    return ready,graph,bits,x,today.count(BRIDGE)


def outcomes(live,shut):
    a,b = live[0],shut[0]
    return (int(a and not b),int(b and not a),a*b,(1-a)*(1-b),
            int(a and not b and not LINKS[live[1] & ~BRIDGE]&1))


def one_car(j):
    return tuple(int(i==j) for i in POINTS)


def terminal_records():
    states = list(backgrounds(1))+list(backgrounds(2))
    return {s:[evaluate(s,w) for w in product(ORDERS,repeat=3)] for s in states}


def common(row,worlds):
    return int(not row[0] and all(entry[0] for entry in worlds))


def short_window(marks,h):
    dock = one_car(1)
    acc = [0]*6
    for word in product(ORDERS,repeat=h):
        all_arms = [evaluate(plus(dock,i),word,marks) for i in POINTS]
        g = common(evaluate(dock,word,marks),all_arms)
        for j,x in enumerate((*outcomes(all_arms[1],all_arms[0]),g)):
            acc[j] += x
    return [Fraction(x,12**h) for x in acc]


def transfer(state,job,kind):
    dock,labels = state[:2]
    i,j = job
    if dock==i:
        return (j,*state[1:])
    change = tuple(j if x==i else x for x in labels)
    if kind=='pair':
        return dock,change
    new = tuple(sorted(set(change)))
    if kind=='many':
        return dock,new
    f = state[2]
    live = LOOP[f][0]
    if i==live:
        if job!=LOOP[f] or f==2:
            return None
        f += 1
    if LOOP[f][0] in new:
        return None
    return dock,new,f


def threshold_counts(state,kind,records):
    dock = one_car(state[0])
    arms = [records[plus(dock,j)] for j in state[1]]
    if kind=='pair':
        return tuple(map(sum,zip(*(outcomes(x,y) for x,y in zip(*arms)))))
    if kind=='many':
        return (sum(common(row,extra) for row,*extra in zip(records[dock],*arms)),)
    phase = state[2]
    if phase==0:
        return 0,0
    # The first marginal 13 is now old. Its isolation leaves only the dock
    # marks. On a decisive outcome the live extra must still be distinct.
    need = LOOP[phase:]
    actual = records[plus(dock,LOOP[phase][0])]
    strict = reset = 0
    for t,(hold,live,w) in enumerate(zip(records[dock],actual,product(ORDERS,repeat=3))):
        if hold[0] or hold[1]&BRIDGE or not hold[3][0] or not LINKS[hold[1] | BRIDGE]&1:
            continue
        if not live[0] or live[4]!=1 or LINKS[live[1] & ~BRIDGE]&1:
            continue
        extra = tuple(job for i,job in enumerate(w) if (live[2] & ~hold[2]) & (1<<i))
        if extra[:len(need)]!=need:
            continue
        # Every wrong placement contains the dock inventory and its marks,
        # so grafting the bridge works there as well.
        if any(entries[t][0] or entries[t][1]&BRIDGE for entries in arms):
            continue
        strict += 1
        reset += live[3]==(1,1,0,0)
    return strict,reset


def continuation(kind,seed,records):
    def branches(state):
        dest = Counter(transfer(state,job,kind) for job in ORDERS)
        dest.pop(None,None)
        return dest,threshold_counts(state,kind,records)
    return discover(seed,branches)


def discounted(model,q):
    # Sum all possible prefixes before the last three orders. The chance
    # of no light order is (q-1)/q. No prefix can carry a negative mass.
    states,actions = model
    A = [[12*q*(state==z)-(q-1)*dest[z] for z in states]
         for state,(dest,_) in zip(states,actions)]
    B = [[12*q*t for t in payoff] for _,payoff in actions]
    raw = solve(A,B)
    factor = Fraction((q-1)**2,12**3*q**3)
    return [[x*factor for x in row] for row in raw]


def cell(day_model,models,q):
    states,actions = day_model
    pi,flux = stationary(states,actions,q)
    onset = sum(flux.values())
    assert onset>0
    early = [Fraction() for _ in range(6)]
    for marks,weight in flux.items():
        for h in (1,2):
            chance = weight/onset*Fraction((q-1)**(h-1),q**h)
            for i,x in enumerate(short_window(marks,h)):
                early[i] += chance*x
    suffix,certs = [],[]
    for kind,model in models.items():
        W = discounted(model,q)
        suffix.extend(W[0])
        for state,row in zip(model[0],W):
            key = (q,kind,state[0],show(state[1]),state[2] if len(state)>2 else -1)
            certs.extend((*key,j,ratio(v)) for j,v in enumerate(row))
    conditional = [e+l for e,l in zip(early+[0,0],suffix)]
    assert sum(conditional[:4])==1 and sum(suffix[:4])==Fraction((q-1)**2,q*q)
    assert 0<=conditional[7]<=conditional[6]<=conditional[4]<=conditional[0]
    assert conditional[5]<=conditional[2]
    strict,reset = conditional[-2:]
    main = (q,len(states),*map(ratio,(onset,q*onset,*conditional,strict/12,reset/12,
                                       onset*strict/12,onset*reset/12)))
    mass = [(q,show(stock),show(trail),ratio(w)) for (stock,trail),w in zip(states,pi)]
    starts = [(q,show(k),ratio(w)) for k,w in sorted(flux.items())]
    bands = [(q,name,*map(ratio,values)) for name,values in
             (('short',early+[0,0]),('long',suffix))]
    return main,mass,starts,certs,bands


TERMS = 'live_only,blocked_only,both,neither,live_only_pivotal,all_sites,strict,reset'


def natural():
    day_model = discover(canonical((2,0,0,0),(0,0,0)),day_options)
    records = terminal_records()
    models = {k:continuation(k,z,records) for k,z in (
        ('pair',(1,(1,0))),('many',(1,(0,1,2,3))),('route',(1,(0,2,3),0)))}
    main,pi,flux,weights,split = [],[],[],[],[]
    for q in (2,7,20):
        row,m,f,c,t = cell(day_model,models,q)
        main.append(row)
        pi.extend(m)
        flux.extend(f)
        weights.extend(c)
        split.extend(t)
    return {
        'natural.csv':table('q,orbits,day_onset,per_request,'+TERMS+
                            ',per_onset,reset_per_onset,day_strict,day_reset',main),
        'stationary.csv':table('q,stock,trail,mass',pi),
        'onsets.csv':table('q,trail,day_mass',flux),
        'tails.csv':table('q,system,dock,places,phase,field,mass',weights),
        'spacing.csv':table('q,band,'+TERMS,split)}


if __name__=='__main__':
    print(natural()['natural.csv'])
