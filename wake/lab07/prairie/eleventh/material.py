"""One pulse, removal, all constant retention subsets and one matched displacement."""
from collections import Counter
from itertools import permutations,product
from channels import (ROADS,Trace,frames,read,table,measure,film,day,pack,wet,loop)

PULSE = ('id main begin original original_steady original_wet original_use once once_steady '
         'once_wet once_use delay delay_steady delay_wet delay_use ordinary only_m away '
         'sufficient minimum sets')
SUB = 'id mask stable live uses size accepted'
CUTS = ('id trial phase state film baseline actual kept candidates capacity aligned '
        'action price gain loss hit miss')
ITEMS = 'id trial phase vector placed action price stable live repeat size sign'
PERMS = tuple(permutations(range(6)))
MASKS = tuple(product(range(2),repeat=6))


def move(v,order):
    return tuple(v[i] for i in order)


def add(x,y):
    return tuple(a+b for a,b in zip(x,y))


def retained(b,h,m):
    no = b.step(h,m)
    yes = b.step(h,m,film(h))
    delta = tuple(a-z for a,z in zip(yes,no))
    assert min(delta)>=0
    return no,yes,delta


def facts(t):
    return int(bool(t.steady and t.use)),t.steady,t.wet,t.use


def sign(source,target):
    return ('hit' if target else 'loss') if source else ('gain' if target else 'miss')


def challenge(f,h,arm,phase):
    b,m = f.rig,f.rescue
    z,y,v = retained(b,h,b.choose(h))
    source = facts(measure(b.run(y,film),m))[0]
    c = Counter()
    out = []
    for u in sorted(set(permutations(v))-{v}):
        c['candidates'] += 1
        s = add(z,u)
        if max(s)>b.cap:
            continue
        c['capacity'] += 1
        if wet(s)!=wet(y):
            continue
        c['aligned'] += 1
        assert sum(s)==sum(y)
        action = int(b.choose(s)==b.choose(y))
        price = int(b.menu(s)==b.menu(y))
        c['action'] += action
        c['price'] += price
        t = measure(b.run(s,film),m)
        tag = sign(source,facts(t)[0])
        c[tag] += 1
        out.append((f.n,arm,phase,pack(u),pack(s),action,price,t.steady,t.wet,t.use,t.length,tag))
    front = f.n,arm,phase,pack(h),pack(film(h)),pack(z),pack(y),pack(v)
    return (*front,*(c[k] for k in CUTS.split()[len(front):])),out


def intervene(f,selected):
    b,m = f.rig,f.rescue
    open_run = b.run(f.broken,film)
    orig = measure(open_run,m)
    h = day(open_run,orig.first-1)
    # Dates below are relative to the first internal connection morning.
    v = measure(b.run(h,film),m)
    later = {}
    rows = []
    for mask in MASKS:
        def retain(x):
            return tuple(a*n for a,n in zip(film(x),mask))
        trial = b.run(h,retain)
        s = measure(trial,m)
        later[mask] = facts(s)[0]
        rows.append((f.n,pack(mask),s.steady,s.wet,s.use,s.length,later[mask]))
    assert later[(1,)*6]==facts(v)[0]
    assert later[(0,)*6]==facts(measure(f.plain,m))[0]
    partial = tuple(int(i in ROADS[m]) for i in range(6))
    away = tuple(1-k for k in partial)
    win = [p for p,val in later.items() if val]
    least = min(map(sum,win),default=-1)
    sets = ','.join(pack(p) for p in win if sum(p)==least) or '-'
    def first_only(on):
        start = b.step(h,b.choose(h),film(h) if on else (0,)*6)
        tr = b.run(start,None if on else film)
        return measure(Trace((h,)+tr.states,b.choose(h)+tr.moves,tr.start+1),m)
    pulse = (f.n,int(selected),pack(h),*facts(v),*facts(first_only(True)),
             *facts(first_only(False)),later[(0,)*6],later[partial],later[away],len(win),least,sets)
    cases = [challenge(f,h,'first',0)]
    if selected:
        cases.extend(challenge(f,t,'cycle',i) for i,t in enumerate(loop(open_run)))
    return pulse,rows,cases


def split(outputs,prefix,names,items,n=24000):
    for i in range(0,max(len(items),1),n):
        outputs[f'{prefix}{i//n}.tsv'] = table(names,items[i:i+n])


def tables():
    relevant = {int(r['id']) for r in read('return.tsv') if r['main']=='1'}
    pulses,filters,counts,details = [],[],[],[]
    for f in frames():
        p,ways,swaps = intervene(f,f.n in relevant)
        pulses.append(p)
        filters.extend(ways)
        for a,b in swaps:
            counts.append(a)
            details.extend(b)
    assert len(counts)==1200 and len(filters)==45952
    out = {'pulse.tsv':table(PULSE,pulses),'subsets.tsv':table(SUB,filters),
           'places.tsv':table(CUTS,counts)}
    split(out,'swaps',ITEMS,details)
    return out
