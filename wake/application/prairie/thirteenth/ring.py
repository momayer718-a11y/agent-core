"""Parallel one-cell moves, station shipments and wear at the two remote banks."""
from collections import namedtuple
import json

LIMIT = 50000
TRANSIT = 5
WALL = (1,2,3,4,8)
Run = namedtuple('Run','start period hits queue words')


def traffic(n,p,q,d,mode='cross'):
    size = p*n
    cars = set(range(0,size,p))
    past = {}
    words = [0]*n
    t = hits = queue = 0
    while True:
        if t>=q+d:
            state = frozenset(cars)
            if state in past:
                first = past[state]
                return Run(first,t-first,hits,queue,tuple(words))
            if len(past)>=LIMIT:
                return None
            past[state] = t
        busy = q<=t<q+d
        new = set()
        for x in cars:
            dest = (x+1)%size
            if dest in cars:
                queue += 1
                dest = x
            elif busy and (mode=='halt' or (mode=='cross' and x==0)):
                hits += 1
                dest = x
            if dest!=x and x%p==0:
                words[x//p] |= 1<<t
            new.add(dest)
        if len(new)!=n:
            raise ArithmeticError('tote count')
        cars = new
        t += 1


def counts(run):
    return [(x>>run.start).bit_count() for x in run.words]


def abrasion(run):
    # The same delay on both banks translates all contacts by TRANSIT.
    # A difference in the periodic tail eventually removes any finite plate.
    return [[(x^y).bit_count() if x>>run.start==y>>run.start else None
             for x in run.words] for y in reversed(run.words)]


def plates(wear,h):
    return [sum(1<<i for i,loss in enumerate(row) if loss is not None and loss<h)
            for row in wear]


def judge(remaining,rates):
    # Only the evaluator supplies the relation between outlets and origins.
    n = len(remaining)
    distinct = mask = upright = reverse = live = 0
    for j,choices in enumerate(remaining):
        src = n-1-j
        live += choices.bit_count()
        if choices==1<<src:
            mask |= 1<<src
            distinct += 1
        if choices:
            if choices & -choices == 1<<src:
                upright += rates[src]
            if choices.bit_length()-1==src:
                reverse += rates[src]
    far = max((min(i,n-i) for i in range(n) if mask>>i&1),default=-1)
    return [mask,far,live,upright,reverse,sum(rates),
            int(distinct==n and min(rates)>0)]


def evaluate(run):
    rates = counts(run)
    friction = abrasion(run)
    return [judge(plates(friction,h),rates) for h in WALL]


def crossing(n,p,q,d,connected=True,loaded=True,shared=True,unload=True):
    # A crossing takes d ticks. Only reservation of the shared edge reaches
    # the circulating carts. Where the side load ends up cannot affect them.
    work = connected and loaded
    mode = 'cross' if work and shared else 'separate'
    return traffic(n,p,q,d,mode), [int(work),d if mode=='cross' else 0,int(work and unload)]


def controls(n,p,q,d,main):
    # The first three cases all have no crossing reservation on the ring.
    # A discarded load and an accepted load take the same crossing time.
    free,closed = crossing(n,p,q,d,connected=False)
    idle,empty = crossing(n,p,q,d,loaded=False)
    fly,over = crossing(n,p,q,d,shared=False)
    dumped,discard = crossing(n,p,q,d,unload=False)
    pause = traffic(n,p,q,d,'halt')
    if free is None or pause is None:
        raise RuntimeError('unresolved control')
    if (free!=idle or idle!=fly or dumped!=main or
        [closed,empty,over,discard]!=[[0,0,0],[0,0,0],[1,0,1],[1,d,0]]):
        raise ArithmeticError('reservations')
    base = evaluate(free)
    stopped = evaluate(pause)
    locked = judge([(1<<n)-1]*n,counts(main))
    if not all(r==base[0] for r in base+stopped) or free.hits:
        raise ArithmeticError('common mode')
    return dict(free=base[0],pause_hits=pause.hits,locked=locked)


def record(n,p,q,d):
    m,route = crossing(n,p,q,d)
    if route!=[1,d,1]:
        raise ArithmeticError("load")
    if m is None:
        return dict(n=n,p=p,q=q,d=d,unresolved=True)
    observed = evaluate(m)
    return dict(n=n,p=p,q=q,d=d,start=m.start,period=m.period,
                hits=m.hits,queue=m.queue,classes=len(set(m.words)),
                words=[format(x,'x') for x in m.words],scores=observed,
                **controls(n,p,q,d,m))


def survey():
    for n in range(2,33):
        for q in range(2):
            for d in range(1,2*n+1):
                yield record(n,2,q,d)


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')))
