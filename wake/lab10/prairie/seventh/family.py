"""Fourth registration. Find the fate of a pin without assuming a return."""
from collections import Counter, defaultdict
from itertools import combinations
from typing import NamedTuple

from cuts import Budget, canonical
from junction import LIMIT, START, csv_text, lower, movable, save, starts, upper
from shoes import seq

PASS = (0,2,4,6,8,11)
FIXED = sum(1 << j for j in (2,8,16))


def layout(q):
    return sum(1 << j for j in range(13*q+2) if -j % 13 in PASS)


def thinner(q):
    x = j = 0
    for n in [4]*6 + [6]*(q-4):
        for _ in range(n):
            x |= 1 << j
            j += 2
        j += 1
    assert j == 13*q+2 and x.bit_count() == 6*q
    return x


def covers(x,m):
    # Test all rotations at the fixed feet in one ring of bits.
    y = x | (x << m)
    full = (1 << m)-1
    return ((y >> 2) | (y >> 8) | (y >> 16)) & full == full


class Trial(NamedTuple):
    drop: int
    pre: int
    period: int
    flow: tuple
    uses: int
    queued: int
    stalled: int
    three: int
    zero: int
    loop: tuple


def run(m, x, pads, budget, tag, mode='U', *, full=False, shim=7, trace=None):
    a, b, c = START, 0, x
    seen, trajectory = {}, []
    drop = -1
    used = pa = pb = pc = waiting = 0
    queue = stalls = alone = 0
    zero = 1
    for t in range(LIMIT+1):
        hold = pads & c
        if not hold:
            if t < 7:
                zero = 0
            if t >= shim and drop < 0:
                drop = t
        if drop >= 0 and not full:
            budget.log(tag,t)
            return Trial(drop,-1,0,(),used,queue,stalls,int(alone==pads),zero,())
        alive = drop < 0
        if t >= (11 if mode == 'once' else 7):
            key = a,b,c,alive
            if key in seen:
                start, j, v, i1, i2, i3, w = seen[key]
                budget.log(tag,t)
                counts = used-v,pa-i1,pb-i2,pc-i3,waiting-w
                loop = tuple(trajectory[j:]) if alive and mode == 'U' else ()
                return Trial(drop,start,t-start,counts,used,queue,stalls,
                             int(alone==pads),zero,loop)
            seen[key] = t,len(trajectory),used,pa,pb,pc,waiting
            if alive and mode == 'U':
                trajectory.append((a,b,c))
        if t == LIMIT:
            raise RuntimeError(('unresolved',tag,m,x,pads))
        if t >= 7 and alive and hold and not hold & (hold-1):
            alone |= hold
        stuck = c ^ movable(c,m)
        if stuck:
            queue = 1
            if stuck & pads:
                stalls = 1
        enabled = alive and mode != 'off' and not (mode == 'S' and t == 6)
        sweep = b == 3 and mode != 'free' and not (mode == 'once' and t >= 11)
        na, nb, use, da, db = upper(a,b,enabled)
        nc, dc, wait = lower(c,m,sweep)
        if trace is not None and t <= 26:
            trace.append((m,mode,t,a,b,c,int(alive),hold,stuck,use,int(sweep),wait,da,db,dc))
        used += use
        pa += da
        pb += db
        pc += dc
        waiting += wait
        a,b,c = na,nb,nc
    raise AssertionError


def intervene(m, state, pads, budget, mode):
    a,b,c = state
    seen = set()
    for t in range(LIMIT+1):
        if not pads & c:
            budget.log(mode,t)
            return t
        if t:
            if (a,b,c) in seen:
                budget.log(mode,t)
                return -1
            seen.add((a,b,c))
        if t == LIMIT:
            raise RuntimeError(('unresolved cut',m,state,pads,mode))
        ok = mode != 'ban' and not (mode == 'skip' and t == 0)
        c,_,_ = lower(c,m,b == 3 and mode != 'cut')
        a,b,_,_,_ = upper(a,b,ok)
    raise AssertionError


def probes(m, loop, pads, budget):
    cut, use, skip, ban = [], [], [], []
    for j, state in enumerate(loop):
        cut.append(intervene(m,state,pads,budget,'cut'))
        if upper(*state[:2],True)[2]:
            use.append(j)
            skip.append(intervene(m,state,pads,budget,'skip'))
            ban.append(intervene(m,state,pads,budget,'ban'))
    assert use
    return use,cut,skip,ban


def constructed(budget):
    stock, geometry, rates, checks, traces = [], [], [], [], []
    for q in range(2,65):
        m,k = 13*q+2,6*q+1
        x = layout(q)
        assert x.bit_count()==k and movable(x,m)==x
        assert x >> (m-10) & 1 and not (x >> (m-3) & 1)
        delete = sum(covers(x ^ (1 << i), m) for i in range(m) if x >> i & 1)
        other = thinner(q) if q>=4 else None
        if other is not None:
            assert movable(other,m)==other
        stock.append((q,m,k,x,int(covers(x,m)),delete,other if other is not None else '',
                      int(covers(other,m)) if other is not None else ''))
        for feet in combinations(range(2,17,2),3):
            p = sum(1 << j for j in feet)
            proposed = feet[0]==2 and feet[-1]==16
            trace = traces if p==FIXED and q in (2,3) else None
            u = run(m,x,p,budget,'build_U',full=proposed,trace=trace)
            s = run(m,x,p,budget,'build_S','S',full=proposed,trace=trace)
            geometry.append((q,*feet,p,u.drop,s.drop,u.uses,s.uses,u.queued,u.stalled,u.three,u.zero))
            if not proposed:
                continue
            off = run(m,x,p,budget,'off','off',full=True,trace=trace)
            for label, r in zip(('U','S','off'), (u,s,off)):
                rates.append((q,feet[1],label,r.drop,r.pre,r.period,*r.flow))
            if not u.loop:
                continue
            wheel = canonical(u.loop)
            tests = probes(m,wheel,p,budget)
            z = run(m,x,p,budget,'no_shim',shim=0)
            zs = run(m,x,p,budget,'no_shim_S','S',shim=0)
            free = run(m,x,p,budget,'free','free',trace=trace)
            once = run(m,x,p,budget,'once','once',trace=trace)
            checks.append((q,feet[1],wheel[0][2],z.drop,zs.drop,free.drop,once.drop,
                           *(seq(v) for v in tests)))
    return {
        'rings.csv':csv_text('q m k mask covers after_delete thinner thin_covers',stock),
        'mounts.csv':csv_text('q left middle right pads dU dS usesU usesS queued stalled three zero',geometry),
        'flows.csv':csv_text('q middle mode drop pre period uses a b c waits',rates),
        'family_cuts.csv':csv_text('q middle seed zeroU zeroS free once use cut skip ban',checks),
        'family_trace.csv':csv_text('m mode t a b c live contact stuck use sweep stop passA passB passC',traces)}


def early_s(m,x):
    # No contact at 3, no C request at 9. S is free up to and including 15.
    for t in range(7,16):
        if not FIXED & ((x << t) | (x >> (m-t))):
            return t
    return -1


def complete(budget):
    bins = defaultdict(Counter)
    hist = Counter()
    wheels = {}
    admissions, counts, entries, phase = [],Counter(),[],[]
    for m in range(17,29):
        for x in starts(m):
            k = x.bit_count()
            ct = bins[m,k]
            ct['free_n'] += 1
            ct['free_live'] += int(covers(x,m))
            if (x >> (m-3)) & 1 or not (x >> (m-10)) & 1:
                continue
            u = run(m,x,FIXED,budget,'fixed_U')
            ds = early_s(m,x)
            budget.log('fixed_S',ds if ds!=-1 else 15)
            hist[m,k,u.drop,ds] += 1
            ct['n'] += 1
            ct['U_live'] += u.drop==-1
            ct['S_early'] += 11<=ds<=15
            if u.drop==-1 and 11<=ds<=15:
                wheel = canonical(u.loop)
                seed = wheel[0][2]
                assert wheels.setdefault((m,seed),wheel)==wheel
                counts[m,seed] += 1
                admissions.append((m,k,x,seed,ds,u.zero,u.queued,u.stalled,u.three))
    flags = {}
    for (m,seed),wheel in sorted(wheels.items()):
        use,cut,skip,ban = probes(m,wheel,FIXED,budget)
        need = int(-1 not in cut)
        mutual = int(need and -1 not in ban)
        phase.append((m,seed,counts[m,seed],len(wheel),need,mutual,
                      *(seq(v) for v in (use,cut,skip,ban))))
        flags[m,seed] = need,mutual
    for row in admissions:
        m,k,x,seed,ds,zero,queued,stalled,three = row
        need,mutual = flags[m,seed]
        ct = bins[m,k]
        no_free = int(ct['free_live']==0)
        strong = int(mutual and no_free and three and not stalled)
        entries.append((*row,need,mutual,no_free,strong))
        ct['entry'] += 1
        ct['need'] += need
        ct['mutual'] += mutual
        ct['no_free'] += no_free
        ct['strong'] += strong
        ct['strong_no_queue'] += strong and not queued
        ct['strong_zero'] += strong and zero
    cols = 'free_n free_live n U_live S_early entry need mutual no_free strong strong_no_queue strong_zero'
    return {
        'fixed.csv':csv_text('m k '+cols,((*key,*(ct[n] for n in cols.split())) for key,ct in sorted(bins.items()))),
        'fixed_loss.csv':csv_text('m k dU dS_to15 count',((*key,n) for key,n in sorted(hist.items()))),
        'fixed_entry.csv':csv_text('m k mask seed dS zero queued stalled three need mutual no_free strong',entries),
        'fixed_cuts.csv':csv_text('m seed entries period need mutual use cut skip ban',phase)}


def make():
    budget = Budget(1_250_000, 200_000_000)
    tables = constructed(budget)
    tables.update(complete(budget))
    tables['fourth_cost.csv'] = budget.table()
    return tables


if __name__ == '__main__':
    save(make)
