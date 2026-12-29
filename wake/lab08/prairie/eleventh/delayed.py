"""Split a long word at the last L days. Keep counts of every named prefix."""
from collections import Counter
from functools import cache
from math import comb

from carts import (POINTS,JOBS,BRIDGE,EDGE,LINKS,LOOP,EXAMPLE,backgrounds,diagnose,
                   show,trips,plus,prepare,ship,step,surface,table)


def advance(phase,job):
    if phase<0 or phase>=3:
        return phase
    return phase+1 if job==LOOP[phase] else -1


def prefix_counts(k):
    # The extra car moves only when a job at its location would otherwise fail.
    # All initial positions move together once they have met.
    stages = {}
    levels = {}
    counts = {}
    firsts = {}
    for b in backgrounds(k):
        base = plus(b,1)
        counts[base,1,0] = 1
        firsts[base,1,0] = b,()
    for t in range(1,11):
        nxt,egs = Counter(),{}
        for (base,x,phase),weight in counts.items():
            b,word = firsts[base,x,phase]
            for job in JOBS:
                h,used = ship(base,job)
                move = not used and x==job[0]
                new = h,job[1] if move else x,advance(phase,job) if move else phase
                nxt[new] += weight
                candidate = b,word+(job,)
                if new not in egs or candidate<egs[new]:
                    egs[new] = candidate
        counts,firsts = nxt,egs
        totals = Counter()
        for (_,_,phase),wt in counts.items():
            totals[phase] += wt
        assert sum(totals.values())==comb(k+3,3)*10**t
        levels[t] = totals,min((firsts[z] for z in counts if z[2]==3),default=None)

    def grow(b,word,base,loc,phase):
        if len(word)==5:
            return
        for job in JOBS:
            after,used = ship(base,job)
            where = loc if used else tuple(job[1] if x==job[0] else x for x in loc)
            f = advance(phase,job) if loc[1]!=where[1] else phase
            # A prior 21 already expired. A deviating beginning cannot qualify.
            # If 0 and 1 merge, any subsequent distinguishing 21 is impossible.
            if f in (-1,3) or where[0]==where[1]:
                continue
            w = word+(job,)
            bucket = stages.setdefault(len(w),{})
            slot = bucket.setdefault((after,where,f),[0,(b,w),[]])
            slot[0] += 1
            if f and where[1] not in where[2:]:
                slot[2].append((b,w))
            grow(b,w,after,where,f)

    for b in backgrounds(k):
        grow(b,(),plus(b,1),tuple(POINTS),0)
    return levels,stages


def late_options(base,blocked,phase,L):
    # End-of-window criteria only. All earlier tracks have expired by H.
    counts,first,tuples = Counter(),{},[]
    live = (1,3,2)[phase]

    def follow(stock,u,v,f,g,ga,gb,word):
        if len(word)==L:
            if f!=3:
                return
            level = 2
            actual = g | ga
            control = g | gb
            if ((stock[0] or u==0) and LINKS[actual]&1 and
                not ((stock[0] or v==0) and LINKS[control]&1) and
                    not (stock[0] and LINKS[g]&1)):
                level = 3
                # The first 13 must precede this window. Its split-off print
                # has therefore also expired in the mid-route isolation arm.
                if (phase and not LINKS[actual & ~BRIDGE]&1 and stock[0] and
                        LINKS[g | BRIDGE]&1 and LINKS[control | BRIDGE]&1):
                    level = 4
                    permitted = 0
                    for j in POINTS:
                        extra = plus(base,j)
                        marks = 0
                        for demand in word:
                            extra,bit = ship(extra,demand)
                            marks |= bit
                        if not marks&BRIDGE and not (extra[0] and LINKS[marks]&1):
                            permitted |= 1 << j
                    assert permitted & (1 << blocked) and not permitted & (1 << live)
                    tuples.append((word,permitted))
            for z in range(2,level+1):
                counts[z] += 1
                first.setdefault(z,word)
            return
        if f!=3 and (u==v or 3-f>L-len(word)):
            return
        for job in JOBS:
            origin,dest = job
            after,edge = ship(stock,job)
            if edge==BRIDGE:
                continue
            a = not edge and u==origin
            b = not edge and v==origin
            delta = EDGE[job]
            if delta==BRIDGE and (b or (a and f!=2)):
                continue
            next_phase = advance(f,job) if a else f
            if next_phase<0:
                continue
            follow(after,dest if a else u,dest if b else v,next_phase,g | edge,
                   (ga | delta) if a else ga,(gb | delta) if b else gb,word+(job,))

    follow(base,live,blocked,phase,0,0,0,())
    return counts,first,tuples


def replay(b,word,L,initial=None):
    states = prepare(b,L) if initial is None else initial
    phase = first = finish = lost = gained = lack = extra = 0
    clear = True
    for day,job in enumerate(word,1):
        results = [step(s,job) for s in states]
        states = tuple(r[0] for r in results)
        _,x,ax = results[0]
        _,y,cy = results[1]
        if y and not results[4][1] and 0<=phase<3:
            phase = advance(phase,job)
            if phase==1:
                first = day
            elif phase==3:
                finish = day
        clear &= bool(cy&1)
        lost += x and not y
        gained += y and not x
        lack += (ax & ~cy & ~1).bit_count()
        extra += (cy & ~ax & ~1).bit_count()
    level,service,film,cut,piv = diagnose(states,L,len(word),phase,first,finish,clear)
    return ((phase,first,finish,level,service,film,cut,piv,int(clear),lost,gained,lack,extra),
            states)


COLUMNS = ('K,L,H,total,deviated,pending0,pending1,pending2,loop,survives,usable,depends,'
           'specific,unbroken,loss_cases,gain_cases,net_negative,lost_jobs,gained_jobs,'
           'lost_other,gained_other')


def solve(k):
    levels,prefix = prefix_counts(k)
    choices = cache(late_options)
    rows,examples,inventory = [],[],[]
    for L in (3,4,5):
        for s in range(1,6):
            H = L+s
            overall,loop = levels[H]
            total = Counter()
            sample = {}
            if loop is not None:
                sample['loop'] = loop

            def take(label,case):
                if label not in sample or case<sample[label]:
                    sample[label] = case

            for (stock,loc,phase),(weight,head,keepers) in prefix[s].items():
                assert loc[1]==(1,3,2)[phase]
                add,first,valid = choices(stock,loc[0],phase,L)
                for d,key in ((2,'survives'),(3,'usable'),(4,'depends')):
                    total[key] += add[d]*weight
                    if d in first:
                        take(key,(head[0],head[1]+first[d]))
                if not keepers:
                    continue
                for tail,allowed in valid:
                    if not all(allowed & (1 << j) for j in loc[2:]):
                        continue
                    for b,source in keepers:
                        word = source+tail
                        detail,_ = replay(b,word,L)
                        assert detail[3]==5
                        _,start,finish,_,_,_,_,_,clear,loss,gain,lack,extra = detail
                        inventory.append((k,L,H,b,word,detail))
                        total['specific'] += 1
                        total['unbroken'] += clear
                        total['loss_cases'] += loss>0
                        total['gain_cases'] += gain>0
                        total['net_negative'] += loss>gain
                        total['lost_jobs'] += loss
                        total['gained_jobs'] += gain
                        total['lost_other'] += lack
                        total['gained_other'] += extra
                        take('specific',(b,word))
                        if clear:
                            take('unbroken',(b,word))
                        if loss:
                            take('lost',(b,word))
                        if loss>gain:
                            take('net_negative',(b,word))
            row = (k,L,H,sum(overall.values()),*(overall[j] for j in (-1,0,1,2,3)),
                   *(total[name] for name in COLUMNS.split(',')[9:]))
            assert all(x>=y for x,y in zip(row[8:13],row[9:14]))
            rows.append(row)
            for label,(b,word) in sorted(sample.items()):
                d,_ = replay(b,word,L)
                examples.append((k,L,H,label,show(b),trips(word),*d))
            if step.cache_info().currsize>180000:
                step.cache_clear()
    choices.cache_clear()
    step.cache_clear()
    surface.cache_clear()
    return rows,examples,sorted(inventory)


def later():
    rows,examples,cases = [],[],[]
    for k in (0,1,2):
        a,b,c = solve(k)
        rows.extend(a)
        examples.extend(b)
        cases.extend(c)
    assert len(cases)==sum(r[12] for r in rows)
    return {
        'later.csv':table(COLUMNS,rows),
        'later_examples.csv':table(EXAMPLE,examples)},cases


if __name__=='__main__':
    print(later()[0]['later.csv'])
