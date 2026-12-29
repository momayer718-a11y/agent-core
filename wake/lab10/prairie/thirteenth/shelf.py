"""Experiment 5. Actual lift distances decide when an extra load leaves the ropes."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from hoist import save, tab
from orders import rails
from network import level, word

WEIGHTS = (2,6,7,10,11,14)
ARMS = ('separate','constant','together','empty')
EXAMPLES = (('1023','2103','3201','0123'), ('1023','2301','3201','0123'))
FIELDS = ['off','first_shelf','before_shelf','quiet','tie','land0','land1','land2','land3',
          'steps_after','last_turn','end','steps','time','near','base','extra','loss','heat','segments']
TRACE = ['example','arm','phase','start','duration','ports','price','rates','heights',
         'tooth','land','next','near','base','extra','loss','heat']


@lru_cache(maxsize=32768)
def drive(route,price,load,f2):
    demand = [2]*4
    demand[0] += 2*load
    edges = []
    for i,j in enumerate(route):
        if i != j:
            edges.append((i,j))
        demand[i] += 2*price[i]
        demand[j] += 2*price[i]
    v = level(tuple(demand),edges,f2)
    rise = tuple((v[i]+v[j])/2 for i,j in enumerate(route))
    slip = tuple(abs(v[i]-v[j]) for i,j in enumerate(route))
    work = (v[0]*load,2*sum(rise),2*sum(z*(k-1) for z,k in zip(rise,price)),
            sum(v),F(f2,2)*sum(slip))
    assert min(v)>0 and sum(work)==4
    return v,rise,slip,work


def lift(paths,c,f2,s,arm,record=None):
    route = tuple(order[0] for order in paths)
    detent = [0]*4
    rem = [F(0)]*4
    price = [c]*4
    heights = [F(0)]*4
    lands = [None]*4
    ledger = [F(0)]*5
    clock = F(0)
    off = first = before = quiet = tie = last = None
    after = count = 0
    watch = True
    for phase in ('free','slack','raise','settle'):
        w = (2*c+3) if arm!='empty' and phase=='raise' else 0
        distance = F(1)
        while distance:
            if count == 128:
                return None
            count += 1
            v,rise,slip,work = drive(route,tuple(price),w,f2)
            options = [(1-rem[i])/u for i,u in enumerate(slip) if u]
            if phase!='settle':
                options.append(distance/v[0])
            if watch:
                options.extend((s-heights[i])/rate for i,rate in enumerate(rise) if lands[i] is None)
            dt = min(options) if options else F(1)
            assert dt>0
            if phase!='settle':
                distance -= v[0]*dt
            elif not options:
                distance = F(0)
            clock += dt
            values = tuple(p*dt for p in work)
            for k,z in enumerate(values):
                ledger[k] += z
            changed, arrived = [], []
            for i in range(4):
                heights[i] += rise[i]*dt
                rem[i] += slip[i]*dt
                if watch and lands[i] is None and heights[i] == s:
                    arrived.append(i)
                assert 0 <= rem[i] <= 1
                if rem[i]==1:
                    changed.append(i)
                    rem[i] = F(0)
            old = route
            former = tuple(price)
            if arrived and first is None:
                first,before,quiet,tie = clock,word(route),int(not any(slip)),len(changed)
            if changed:
                if first is not None and clock>first:
                    after += len(changed)
                last = clock
                for i in changed:
                    detent[i] += 1
                    assert detent[i] < len(paths[i])
                route = tuple(paths[i][detent[i]] for i in range(4))
            removed = []
            if arrived:
                if arm == 'constant':
                    watch = False
                else:
                    removed = list(range(4)) if arm=='together' else arrived
                    for i in removed:
                        price[i] = 1
                        lands[i] = clock
                    watch = any(t is None for t in lands)
            if record is not None:
                name,rows = record
                group = lambda seq:' '.join(map(str,seq))
                rows.append((name,arm,phase,clock-dt,dt,word(old),group(former),
                             group(v),group(heights),group(changed),group(removed),
                             word(route),*values))
        if phase=='raise':
            off = clock
    assert first is not None and not any(slip) and not watch
    assert sum(ledger) == 4*clock
    assert ledger[0] == (0 if arm=='empty' else 2*c+3)
    if arm in ('separate','empty'):
        assert ledger[2] == 8*(c-1)*s
    elif arm == 'together':
        assert ledger[2] <= 8*(c-1)*s
    return (off,first,before,quiet,tie,*lands,after,last,word(route),sum(detent),
            clock,*ledger,count)


def build(verbose=False):
    paths = list(rails())
    out = {}
    samples = [TRACE]
    counts, changes, traps = Counter(),Counter(),Counter()
    for f2,s in product((0,1),(10,26)):
        raw = {a:[['C','path0','path1','path2','path3',*FIELDS]] for a in ARMS}
        for c in WEIGHTS:
            for order in paths:
                code = tuple(map(word,order))
                example = EXAMPLES.index(code) if (f2,s,c)==(1,10,11) and code in EXAMPLES else None
                results = {}
                for arm in ARMS:
                    record = (example,samples) if example is not None else None
                    data = lift(order,c,f2,s,arm,record)
                    if data is None:
                        raw[arm].append((c,*code,*(['']*len(FIELDS))))
                        counts[f2,s,c,arm,'cut','cut'] += 1
                        continue
                    raw[arm].append((c,*code,*data))
                    results[arm] = data
                    final = data[11]
                    state = 'all' if final=='0123' else 'wrong'
                    counts[f2,s,c,arm,str(data[3]),state] += 1
                if len(results)!=4:
                    continue
                separate = results['separate']
                assert all(result[:5] == separate[:5] for arm,result in results.items() if arm!='empty')
                for arm in ('constant','together'):
                    changes[f2,s,c,separate[3],arm,int(results[arm][11]=='0123'),
                            int(separate[11]=='0123')] += 1
                if code[0][1]=='0' and code[3][1]=='1':
                    traps[f2,s,c, separate[2],int(separate[9]>0),separate[11],
                          results['constant'][11],results['together'][11]] += 1
        for arm,rows in raw.items():
            out[f'{arm}_{f2}_{s}.csv'] = tab(rows)
        if verbose:
            print('completed',f2,s,flush=True)
    out['shelves.csv'] = tab([['F2','S','C','arm','quiet','result','count'],
                               *[(*k,v) for k,v in sorted(counts.items())]])
    out['gains.csv'] = tab([['F2','S','C','quiet','reference','old','separate','count'],
                            *[(*k,v) for k,v in sorted(changes.items())]])
    out['cycles.csv'] = tab([['F2','S','C','before','restarted','final','constant','together','count'],
                             *[(*k,v) for k,v in sorted(traps.items())]])
    out['delivery.csv'] = tab(samples)
    return out


if __name__ == '__main__':
    save(build(True))
