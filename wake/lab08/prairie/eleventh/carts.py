"""Four stations. Demand never asks how the last consignment went."""
from collections import Counter
from functools import cache
from itertools import combinations, product
from math import comb


def table(head, data):
    return head+'\n'+''.join(','.join(map(str,row))+'\n' for row in data)


POINTS = range(4)
PAIRS = tuple(combinations(POINTS,2))
EDGE = {(u,v):1 << PAIRS.index(tuple(sorted((u,v)))) for u in POINTS
        for v in POINTS if u!=v}
JOBS = tuple((u,v) for u in POINTS for v in POINTS if u!=v and {u,v}!={0,1})
LOOP = ((1,3),(3,2),(2,1))
BRIDGE = EDGE[1,2]
START = EDGE[0,2]
SPUR = EDGE[1,3]


def reach(graph):
    part = [{i} for i in POINTS]
    for i,j in PAIRS:
        if graph & EDGE[i,j]:
            component = part[i] | part[j]
            for v in component:
                part[v] = component
    return sum(EDGE[i,j] for i,j in PAIRS if j in part[i])


LINKS = tuple(reach(g) for g in range(64))


def backgrounds(k):
    return (b for b in product(range(k+1),repeat=4) if sum(b)==k)


def show(values):
    return ' '.join(map(str,values))


def trips(word):
    return ' '.join(str(i)+str(j) for i,j in word)


def plus(stock,i):
    return tuple(x+(i==j) for j,x in enumerate(stock))


def ship(stock,job):
    i,j = job
    if not stock[i]:
        return stock,0
    out = list(stock)
    out[i] -= 1
    out[j] += 1
    return tuple(out),EDGE[job]


def prepare(b,L):
    # The two heavy loads create a common history.
    initial = plus(plus(b,0),0)
    before,one = ship(initial,(0,2))
    stock,two = ship(before,(2,1))
    assert one==START and two==BRIDGE
    assert not LINKS[one]&1 and LINKS[one | two]&1
    dock = plus(b,1)
    assert stock==plus(dock,0)
    assert not LINKS[(one | two) & ~one]&1
    actual = ship(stock,(0,1))[0]  # Repositioning changes no tracks.
    options = tuple(plus(dock,i) for i in POINTS)+(dock,)
    assert actual==options[1] and stock==options[0]
    assert plus(dock,1)==actual
    return tuple((s,(0,)*(L-2)+(one,two)) for s in options)


@cache
def surface(window):
    graph = 0
    for e in window:
        graph |= e
    return graph


@cache
def step(state,job):
    stock,window = state
    after,used = ship(stock,job)
    nxt = window[1:]+(used,)
    return (after,nxt),bool(used),LINKS[surface(nxt)]


def works(state):
    return int(state[0][0]>0 and LINKS[surface(state[1])]&1)


def mask(values):
    return sum(x << i for i,x in enumerate(values))


def diagnose(states,L,H,phase,start,finish,continuous):
    # 0 = no initial crossing. 1 = actual. 2,3 = misplaced. 4 = dock.
    graphs = tuple(surface(s[1]) for s in states)
    access = tuple(works(s) for s in states)
    marks = tuple(int(bool(g & BRIDGE)) for g in graphs)
    level = 0
    blocked,live,_,_,dock = access
    cut = -1
    pivotal = int(live and marks[1] and not LINKS[graphs[1] & ~BRIDGE]&1)
    if phase==3:
        level = 1
        # Sequester just after the first marginal 13. Stocks then equal
        # the dock. Its sole additional print may persist to the test.
        isolated = graphs[4] | (SPUR if start>H-L else 0)
        cut = int(states[4][0][0]>0 and LINKS[isolated]&1)
        if (finish>H-L and states[1][1].count(BRIDGE)==1 and
                not marks[0] and not marks[4]):
            level = 2
            if live and not blocked and not dock:
                level = 3
                graft = all(states[i][0][0]>0 and LINKS[graphs[i] | BRIDGE]&1
                            for i in (0,4))
                if pivotal and graft and not cut:
                    level = 4
                    if not any(marks[2:4]) and not any(access[2:4]):
                        level = 5
    return level,mask(access),mask(marks),cut,pivotal


STAGES = ('all','loop','survives','usable','depends','specific')
FIELDS = ('cases','continuous','pivotal','lost_cases','gained_cases','lost_jobs',
          'gained_jobs','lost_other','gained_other','other_loss_cases','other_gain_cases')


def grid(k,L):
    H = L
    totals = Counter()
    ledger = Counter()
    samples = {}

    def explore(states,word,phase,first,last,clear,lost,gained,lack,extra):
        if len(word)==H:
            level,service,film,cut,pivot = diagnose(states,L,H,phase,first,last,clear)
            yes,no,dock = (int(bool(service & (1 << i))) for i in (1,0,4))
            same_gain = int(service==15)
            ledger[level,yes,no,dock,int(clear),pivot,lost,gained,lack,extra] += 1
            totals[phase] += 1
            totals['all_sites'] += same_gain
            labels = list(STAGES[:level+1])
            labels.append({(1,0):'better',(0,1):'worse',(1,1):'both',(0,0):'neither'}[yes,no])
            if phase in (0,1,2):
                labels.append('pending'+str(phase))
            if phase<0:
                labels.append('deviated')
            if same_gain:
                labels.append('all_sites')
            if level>=2 and yes and not pivot:
                labels.append('bypass')
            if level==5:
                if clear:
                    labels.append('unbroken')
                if lost:
                    labels.append('winner_with_loss')
            if lost:
                labels.append('cost')
            for label in labels:
                if label not in samples:
                    samples[label] = (show(b),trips(word),phase,first,last,level,service,
                                      film,cut,pivot,int(clear),lost,gained,lack,extra)
            return
        for job in JOBS:
            a,x,ax = step(states[0],job)
            c,y,cy = step(states[1],job)
            u = step(states[2],job)[0]
            v = step(states[3],job)[0]
            d,z,_ = step(states[4],job)
            assert not z or (x and y)
            next_phase,f,s = phase,first,last
            if y and not z and 0<=phase<3:
                if job==LOOP[phase]:
                    next_phase += 1
                    if phase==0:
                        f = len(word)+1
                    if phase==2:
                        s = len(word)+1
                else:
                    next_phase = -1
            explore((a,c,u,v,d),word+(job,),next_phase,f,s,clear and bool(cy&1),
                    lost+(x and not y),gained+(y and not x),
                    lack+(ax & ~cy & ~1).bit_count(),extra+(cy & ~ax & ~1).bit_count())

    for b in backgrounds(k):
        explore(prepare(b,L),(),0,0,0,True,0,0,0,0)
        if step.cache_info().currsize>220000:
            step.cache_clear()
    step.cache_clear()
    surface.cache_clear()
    rows,match = {},{}
    for (g,y,x,d,clear,piv,loss,gain,lack,extra),weight in ledger.items():
        profile = (1,clear,piv,int(loss>0),int(gain>0),loss,gain,lack,extra,
                   int(lack>0),int(extra>0))
        for container,key in [(match,(y,x,d))]+[(rows,i) for i in range(g+1)]:
            vec = container.setdefault(key,[0]*len(profile))
            for i,value in enumerate(profile):
                vec[i] += weight*value
    for i in range(6):
        rows.setdefault(i,[0]*len(FIELDS))
    total = comb(k+3,3)*len(JOBS)**H
    assert rows[0][0]==total==sum(totals[i] for i in (-1,0,1,2,3))
    assert rows[1][0]==totals[3]
    idx = k,L,H
    first = (*idx,total,*(totals[i] for i in (-1,0,1,2)),*(rows[i][0] for i in range(1,6)),
             rows[5][1],rows[5][3],totals['all_sites'])
    layers = [(*idx,STAGES[key],*row) for key,row in sorted(rows.items())]
    joint = [(*idx,*key,*row) for key,row in sorted(match.items())]
    examples = [(*idx,label,*v) for label,v in sorted(samples.items())]
    return first,layers,joint,examples


EXAMPLE = ('K,L,H,label,b,word,phase,first,finish,level,service,film,cut,pivotal,continuous,'
           'lost_jobs,gained_jobs,lost_other,gained_other')


def opening():
    first,layers,joint,examples = [],[],[],[]
    for k in (0,1,2):
        for L in (3,4,5):
            a,b,c,d = grid(k,L)
            first.append(a)
            layers.extend(b)
            joint.extend(c)
            examples.extend(d)
    return {
        'first.csv': table('K,L,H,total,deviated,pending0,pending1,pending2,loop,survives,'
                           'usable,depends,specific,unbroken,specific_loss,all_sites',first),
        'layers.csv': table('K,L,H,stage,'+','.join(FIELDS),layers),
        'access.csv': table('K,L,H,live,blocked,dock,'+','.join(FIELDS),joint),
        'first_examples.csv': table(EXAMPLE,examples)}


if __name__=='__main__':
    print(opening()['first.csv'])
