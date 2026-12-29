"""A second window of orders absent from both old words, exactly weighted."""
from collections import Counter, defaultdict
from itertools import product
from math import comb

from tracks import Tracks, bits, table, time, effect
from season import orbits, positions, base_tracks, state_at_nights, costs, residual


def triplets(j, m):
    # q distinct orders in the first 2m slots. Occupy each at least once.
    return sum(comb(j,q)*(j-q)**m*sum((-1)**(q-i)*comb(q,i)*i**(2*m)
                                     for i in range(q+1))
               for q in range(1,min(2*m,j)+1))


def mask(word):
    merged = 0
    for job in word:
        merged |= job
    return merged


def split(past, f1, f2, delayed, base, lo, hi, L, r, unit):
    # Keep even a change hidden by an early renewal in the original F.
    # The replacement N may not renew the same edge.
    events = {}
    for side,f in enumerate((f1,f2)):
        for e, i in delayed:
            x = lo + residual(past+(0,)+f, e, i, L, r, unit)
            assert lo < x < hi
            events.setdefault(x,[]).append((side,i,e))
    if not events:
        yield lo, hi, base, base
        return
    states = [list(base),list(base)]
    top = hi
    for x in sorted(events, reverse=True):
        yield x, top, tuple(states[0]), tuple(states[1])
        for side,i,e in events[x]:
            states[side][i] |= e
        top = x
    yield lo, top, tuple(states[0]), tuple(states[1])


def order(a,b):
    if a==b:
        return 'same'
    extra_a = any(i & ~j for i,j in zip(a,b))
    extra_b = any(j & ~i for i,j in zip(a,b))
    if extra_a and extra_b:
        return 'crossed'
    return 'experienced' if extra_a else 'control'


class Windows:
    def __init__(self,n,m):
        self.world = w = Tracks(n,m)
        self.jobs = w.jobs
        self.paths = w.paths
        self.reach = w.reach
        self.words = list(product(self.jobs,repeat=m))
        self.support = [mask(f) for f in self.words]
        self.size = len(self.words)
        self.all = (1 << self.size)-1
        self.match = {}
        self.bytes = (self.size+7)//8
        for j in self.jobs:
            field = bytearray(self.bytes)
            for i,letters in enumerate(self.support):
                if not letters & j:
                    field[i>>3] |= 1 << (i & 7)
            self.match[j] = int.from_bytes(field,'little')
        self.memo = {}

    def allowed(self,ban):
        keep = self.all
        for j in bits(ban):
            keep &= self.match[j]
        return keep

    def endings(self,old,fresh=0):
        key = old,fresh
        if key in self.memo:
            return self.memo[key]
        g = old[0] | fresh
        self.world.prepare(g)
        ok = self.reach[g] & 1
        if len(old)==1:
            bins = (ok,1-ok)
        else:
            values = [0]*len(old)
            shift = len(self.jobs)**(len(old)-2)
            for j in reversed(self.jobs):
                rest = self.endings(old[1:],fresh | self.paths[g][j][0])
                for i,x in enumerate(rest):
                    values[i] = (values[i] << shift) | x
            bins = (values[0],0,*values[1:]) if ok else (0,*values)
        self.memo[key] = bins
        return bins

    def walk(self,old,word,fresh=0):
        traffic, bills, access = [],[],[]
        for active,j in zip(old,word):
            g = active | fresh
            if g not in self.paths:
                self.world.prepare(g)
            access.append(self.reach[g])
            route,cost = self.paths[g][j]
            fresh |= route
            traffic.append(route)
            bills.append(cost)
        g = old[-1] | fresh
        if g not in self.paths:
            self.world.prepare(g)
        access.append(self.reach[g])
        return tuple(traffic), bills, access

    def outcomes(self,a,b,possible):
        if a==b:
            return [((i,i,0,0,0,0),pool) for i,pool in enumerate(self.endings(a)) if pool]
        partitions = {}
        for idx in positions(possible,self.size):
            word = self.words[idx]
            _,pa,ga = self.walk(a,word)
            _,pb,gb = self.walk(b,word)
            loss = sum((y & ~x & ~1).bit_count() for x,y in zip(ga,gb))
            gain = sum((x & ~y & ~1).bit_count() for x,y in zip(ga,gb))
            key = time(ga),time(gb),loss,gain,*costs(pa,pb)
            if key not in partitions:
                partitions[key] = bytearray(self.bytes)
            partitions[key][idx>>3] |= 1 << (idx & 7)
        out = [(k,int.from_bytes(pool,'little')) for k,pool in partitions.items()]
        assert sum(v.bit_count() for k,v in out)==possible.bit_count()
        for i,bins in enumerate((self.endings(a),self.endings(b))):
            assert all(not (v & ~bins[k[i]]) for k,v in out)
        return out


COLUMNS = ('mass,loss_cases,gain_cases,loss_days,gain_days,first_more,first_less,'
           'second_more,second_less,paid_more,paid_less,paid_more_without_loss')
HEAD = ('n,m,pairs,triples,unit,strict,no_new,eligible,better,equal,worse,protected,lost,'
        'late_e,late_c,late_both,better_twice,better_but_paid_without_loss,'
        'sign_switch_history,order_violation')


def transfer_cell(n,m):
    pool = Windows(n,m)
    w,size = pool.world,pool.size
    L = m+1
    unit = 1 << (5*L)
    floor = unit >> L
    r = 2*L+1
    raw = triplets(len(w.jobs),m)
    insufficient = pool.endings((0,)*L)[-1]
    hist, histories = Counter(),Counter()
    times, examples = {},{}
    directions = Counter()
    for p,mult in orbits(w,m):
        _,log = w.run((0,)*m+(1,),p)
        past = tuple(t[1] for t in log)
        if mask(past) & 1:
            continue
        levels = base_tracks(past,unit)
        stops = sorted({floor,unit} | {v for e,i,v in levels if v > floor})
        batches = defaultdict(dict)
        used = mask(p)
        for lo,hi in zip(stops,stops[1:]):
            base = state_at_nights(levels,m,hi)
            failed = pool.endings(base)[-1]
            assert not failed & ~insufficient
            exact = insufficient & ~failed
            hist['strict'] += mult*(hi-lo)*exact.bit_count()
            delayed = [(e,i) for e,i,v in levels if v==lo]
            for idx in positions(exact,size):
                f = pool.words[idx]
                ban = used | pool.support[idx]
                legal = (len(w.jobs)-ban.bit_count())**m
                if not legal:
                    hist['no_new'] += mult*(hi-lo)
                hist['eligible'] += mult*(hi-lo)*legal
                x,px,ax = pool.walk(base,f)
                y,py,by = pool.walk(base,f,1)
                up,down = costs(px,py)
                assert up and ax[-1] & 1 and by[-1] & 1
                for left,right,a,b in split(past,x,y,delayed,base,lo,hi,L,r,unit):
                    scale = mult*(right-left)
                    replay = 'equal'
                    if a!=b:
                        replay = effect(time(pool.walk(a,f)[2]),time(pool.walk(b,f)[2]))
                    directions[replay] += scale
                    if not legal:
                        continue
                    # Within this group all N produce the same second results.
                    group = batches[a,b].setdefault((ban,replay),[0,0,0,(idx,left,right)])
                    group[0] += scale
                    group[1] += scale*up
                    group[2] += scale*down
                    group[3] = min(group[3],(idx,left,right))
        legal_masks = {}
        for (a,b), groups in batches.items():
            rank = order(a,b)
            distributions = pool.outcomes(a,b,pool.allowed(used))
            for (ban,replay),(mass,first_up,first_down,example) in groups.items():
                if ban not in legal_masks:
                    legal_masks[ban] = pool.allowed(ban)
                legal = legal_masks[ban]
                signs, seen = {},0
                fidx,left,right = example
                for detail,which in distributions:
                    subset = legal & which
                    if not subset:
                        continue
                    count = subset.bit_count()
                    seen += count
                    value = mass*count
                    ta,tb,loss,gain,more,less = detail
                    change = effect(ta,tb)
                    hist[change] += value
                    hist['protected'] += value*(ta==0<tb)
                    hist['lost'] += value*(tb==0<ta)
                    hist['late_e'] += value*(ta==L)
                    hist['late_c'] += value*(tb==L)
                    hist['late_both'] += value*(ta==tb==L)
                    hist['better_twice'] += value*(ta<tb and replay=='better')
                    hist['better_but_paid_without_loss'] += value*(ta<tb and more>0 and loss==0)
                    if ((rank=='experienced' and (ta>tb or loss)) or
                            (rank=='control' and (ta<tb or gain))):
                        hist['order_violation'] += value
                    tally = times.setdefault((replay,ta,tb),[0]*12)
                    fields = (value,value*(loss>0),value*(gain>0),value*loss,value*gain,
                              first_up*count,first_down*count,value*more,value*less,
                              value*(more>0),value*(less>0),value*(more>0 and not loss))
                    for i,y in enumerate(fields):
                        tally[i] += y
                    newidx = (subset & -subset).bit_length()-1
                    flags = [change, replay+'_'+change]
                    if ta<tb and not loss and more:
                        flags.append('better_but_paid_without_loss')
                    if ta==tb==L:
                        flags.append('both_censored')
                    if ta<tb and tb==L:
                        flags.append('escaped_censoring')
                    if ta>tb and ta==L:
                        flags.append('became_censored')
                    trial = (p,fidx,left,right,newidx,detail)
                    for flag in flags:
                        if flag not in examples or trial < examples[flag]:
                            examples[flag] = trial
                    if change not in signs or trial < signs[change]:
                        signs[change] = trial
                assert seen==legal.bit_count()==(len(w.jobs)-ban.bit_count())**m
                label = '_'.join(sorted(signs))
                histories[rank,replay,label] += mass
                if 'better' in signs and 'worse' in signs:
                    hist['sign_switch_history'] += mass
                    if 'switch_a' not in examples or signs['better'] < examples['switch_a']:
                        examples['switch_a'],examples['switch_b'] = signs['better'],signs['worse']
    assert sum(histories.values()) + hist['no_new']==hist['strict']==sum(directions.values())
    assert sum(v[0] for v in times.values())==hist['eligible']<=raw*unit
    assert sum(hist[k] for k in ('better','equal','worse'))==hist['eligible']
    index = n,m
    totals = (*index,size*size,raw,unit,*(hist[k] for k in HEAD.split(',')[5:]))
    rows = [(*index,*k,*v) for k,v in sorted(times.items())]
    classified = [(*index,*k,v) for k,v in sorted(histories.items())]
    traces = []
    for flag,(p,fidx,left,right,newidx,data) in sorted(examples.items()):
        f,new = pool.words[fidx],pool.words[newidx]
        past = tuple(t[1] for t in w.run((0,)*m+(1,),p)[1])
        base = state_at_nights(base_tracks(past,unit),m,right)
        e,c = costs(pool.walk(base,f)[1],pool.walk(base,f,1)[1])
        traces.append((*index,flag,w.show(p),w.show(f),w.show(new),left,right,*data,e,c))
    return totals,rows,classified,traces,directions


def transfer_tables():
    cells,times,groups,examples = [],[],[],[]
    directions = {}
    for n in (4,5,6):
        for m in (2,3,4):
            a,b,c,d,s = transfer_cell(n,m)
            cells.append(a)
            times.extend(b)
            groups.extend(c)
            examples.extend(d)
            directions[n,m] = s
    data = {
        'transfer.csv': table(HEAD,cells),
        'transfer_times.csv': table('n,m,replay,experienced,control,'+COLUMNS,times),
        'transfer_histories.csv': table('n,m,order,replay,available,mass',groups),
        'transfer_examples.csv': table('n,m,event,P,F,N,low,high,experienced,control,loss_days,'
                                       'gain_days,second_more,second_less,first_more,first_less',examples)}
    return data,directions


if __name__ == '__main__':
    print(transfer_tables()[0]['transfer.csv'])
