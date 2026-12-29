"""Exact absorbing probabilities by forward flow on a graph with holding steps."""
from collections import Counter,deque
from fractions import Fraction as F

from dock import START,contact,inlet,csv,selected

ROOT = (START,START,0,-1)
STRAIGHT = (1,1)
KEYS = ('slip_days','further_days','gain_shaft','gain_street','loss_shaft','loss_street',
        'slip_shaft','final_shaft','clamp_shaft','both','live_only','clamp_only','neither',
        'corrected','reversed','erased','live_rate','clamp_rate')


def ratio(x):
    y = F(x)
    return f'{y.numerator:_}/{y.denominator:_}'


def row(values):
    return tuple(ratio(f) for f in values)


def transition(z,job,m,c,k,lag):
    # A reversed mount negates both its pulses and its rod, leaving plate,
    # service and the counterweight unchanged. Use two straight mounts.
    live,fixed,pending,entry = z
    cam = -1 if live[3]==k else 1
    pulses = inlet(job,m,STRAIGHT,1 if pending else cam)
    original = inlet(job,m,STRAIGHT,1)
    a,u = contact(live,cam,pulses,c,k)
    b,v = contact(fixed,1,original,c,k)
    left = max(0,pending-1)
    if entry<0 and a[3]==k:
        assert a==b and selected(a)>=0
        entry = selected(a)
        left = lag
    return (a,b,left,entry),u,v


def settled(z,m,c):
    a,b,d,s = z
    return s>=0 and not d and a[m]==c and a[1-m]==-c and b[0]==b[1]==c


def graph(m,c,k,lag):
    # Distinct successors form a directed acyclic graph. Keep the first
    # breadth-first path for a shortest witness to each absorption class.
    visited = [ROOT]
    words = {ROOT:''}
    edges = {}
    indeg = Counter()
    for z in visited:
        edges[z] = []
        if settled(z,m,c):
            continue
        for j in range(4):
            child,u,v = transition(z,j,m,c,k,lag)
            edges[z].append((child,u,v))
            if child!=z:
                indeg[child] += 1
            if child not in words:
                words[child] = words[z]+str(j)
                visited.append(child)
    queue = deque([ROOT])
    order = []
    while queue:
        z = queue.popleft()
        order.append(z)
        for dest,u,v in edges[z]:
            if dest!=z:
                indeg[dest] -= 1
                if not indeg[dest]:
                    queue.append(dest)
    assert len(order)==len(words)
    return edges,order,words


def state_outcomes(edges,order,m):
    possible = {}
    for z in reversed(order):
        if not edges[z]:
            possible[z] = {int(selected(z[0])==m)}
        else:
            possible[z] = set().union(*(possible[w] for w,_,_ in edges[z] if w!=z))
        assert possible[z]
    return possible


def inspect_path(w,edges,possible,m):
    z = ROOT
    slip = first_fall = locked = touch = 0
    for day,j in enumerate(map(int,w),1):
        a,u,v = edges[z][j]
        if not first_fall and j.bit_count()>int(bool(u)):
            first_fall = day
        if a[3]>=0 and z[3]<0:
            slip = day
        if not touch and z[3]>=0 and not z[2] and j & (1 << m):
            touch = day
        if not locked and possible[a]=={0}:
            locked = day
        z = a
    assert not edges[z] and first_fall and slip and locked
    return slip,first_fall,locked,touch


def evaluate(c,k,lag=0,weights=(1,1,1,1)):
    # weights index empty, A, B, both. They need not depend on the chosen plate.
    scores = Counter()
    table = Counter()
    cases = []
    total = sum(weights)
    assert all(t>0 for t in weights)
    for m in (0,1):
        edges,order,words = graph(m,c,k,lag)
        options = state_outcomes(edges,order,m)
        mass = Counter({ROOT:F(1,2)})
        for z in order:
            choices = edges[z]
            if not choices:
                a,b,d,s = z
                i,r,q = int(s==m),int(selected(a)==m),int(selected(b)==m)
                p = mass[z]
                table[m,i,r,q] += p
                scores['slip_shaft'] += i*p
                scores['final_shaft'] += r*p
                scores['clamp_shaft'] += q*p
                scores[{(1,1):'both',(1,0):'live_only',(0,1):'clamp_only',(0,0):'neither'}[r,q]] += p
                scores['corrected'] += p*(i<r)
                scores['reversed'] += p*(i>r)
                # At the endpoints, either slider position lasts for good.
                scores['erased'] += p/2
                for label,state in [('live_rate',a),('clamp_rate',b)]:
                    lane = selected(state)
                    scores[label] += p*F(weights[1<<lane]+weights[3],total)
                if i>r:
                    w = words[z]
                    cases.append((len(w),m,w,*inspect_path(w,edges,options,m)))
                continue
            exit_weight = sum(v for v,(dest,_,_) in zip(weights,choices) if dest!=z)
            assert exit_weight>0
            # Expected flux per unit of job weight, including holding steps.
            unit = mass[z]/exit_weight
            scores['slip_days' if z[3]<0 else 'further_days'] += total*unit
            for wt,(dest,u,v) in zip(weights,choices):
                if dest!=z:
                    mass[dest] += wt*unit
                if u!=v:
                    if u:
                        scores['gain_shaft' if u==1<<m else 'gain_street'] += wt*unit
                    if v:
                        scores['loss_shaft' if v==1<<m else 'loss_street'] += wt*unit
    assert sum(table.values())==1 and scores['erased']==F(1,2)
    assert scores['slip_shaft']+scores['corrected']-scores['reversed']==scores['final_shaft']
    return tuple(scores[x] for x in KEYS),table,min(cases,default=None)


def summarize(inputs,header,tag):
    cells,terminal,witness = [],[],[]
    for key,parameters in inputs:
        scores,joint,shortest = evaluate(*parameters)
        cells.append((*key,*row(scores)))
        terminal.extend((*key,*index,ratio(p)) for index,p in sorted(joint.items()))
        if shortest:
            witness.append((*key,*shortest))
    return {tag+'.csv':csv(header+','+','.join(KEYS),cells),
            tag+'_joint.csv':csv(header+',drive,slip_shaft,live_shaft,clamp_shaft,mass',terminal),
            tag+'_reversals.csv':csv(header+',days,drive,orders,slip,first_fall,no_return,'
                                     'changed_by_end',witness)}


def run():
    inputs = [((c,k),(c,k)) for c in range(1,7) for k in range(1,7)]
    return summarize(inputs,'C,K','steady')


if __name__=='__main__':
    print(run()['steady.csv'])
