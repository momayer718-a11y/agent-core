"""Controlled denials, equal next states and one different delivery."""
from collections import Counter, defaultdict
from itertools import product
from bed import (EDGES, Trace, pack, encode, tsv, service, cycle, at,
                 roots, compare, loss)

PICK = ('trial day units w_cut u_cut identical W U w_bad u_bad w_last u_last diff')
BINS = ('trial day units common common_win common_tie common_lose common_mixed '
        'pairs win tie lose mixed')
STORE = ('trial arm phase test before alt move other normal same_next same_cost '
         'base_hit alt_hit same_wet same_units strict base_result alt_result base_bad new_bad '
         'base_last new_last diff')
SWITCH = ('trial arm phase when recurrent dawn roads base other intact actual result '
          'stable bad last rate after')
FILTER = 'trial arm phase total same_future equal_stock strict'


def labels(o):
    for arm,path in [('W',o.W),('U',o.U)]:
        for i,h in enumerate(cycle(path)):
            yield (o.trial,arm,i),h
    yield (o.trial,'W',-1),o.W.states[2]


def wet(h):
    return tuple(x>0 for x in h)


def level(b):
    return tuple(1 if k==b.slow else 3 for k in EDGES)


def volume(b,h):
    y,z = b.day(h),b.day(h,True)
    limits = [m-n for m,n in zip(y,z)]
    quantum = level(b)
    assert all(u>=0 and not u%d for u,d in zip(limits,quantum))
    data = defaultdict(dict)
    for k in product(*(range(0,u+1,d) for u,d in zip(limits,quantum))):
        v = tuple(i-j for i,j in zip(y,k))
        effect = loss(b.roll(v))
        if not sum(k):
            assert effect.kind=='H'
            continue
        data[sum(k)][k] = effect
    return data


def matching(o):
    cache_by_state = {}
    for day in range(3,48):
        states = at(o.W,day-1),at(o.U,day-1)
        for h in states:
            if h not in cache_by_state:
                cache_by_state[h] = volume(o.bed,h)
        w,u = (cache_by_state[h] for h in states)
        common_amounts = sorted(w.keys() & u.keys())
        if not common_amounts:
            yield (o.trial,day,0)+(0,)*10,[]
        for n in common_amounts:
            all_scores,common = Counter(),Counter()
            details = []
            for (wk,x),(uk,y) in product(w[n].items(),u[n].items()):
                sign = compare(x,y)
                all_scores[sign] += 1
                if wk==uk:
                    common[sign] += 1
                details.append((o.trial,day,n,pack(wk),pack(uk),int(wk==uk),x.kind,y.kind,
                                x.total,y.total,x.last,y.last,sign))
            def values(c):
                return [sum(c.values())]+[c[k] for k in '+=-?']
            yield (o.trial,day,n,*values(common),*values(all_scores)),details


def clone_row(b,label,h,s,kind):
    before = loss(b.roll(b.day(h,True)))
    original = b.day(h)
    x,y = b.day(h,True),b.day(s,True)
    equal = b.day(s)==original and b.choose(s)==b.choose(h)
    fees = b.price(h)==b.price(s)
    mask = wet(x)==wet(y)
    count = sum(x)==sum(y)
    strict = equal and fees and mask and count and wet(h)==wet(s) and sum(h)==sum(s)
    altered = loss(b.roll(y)) if equal else None
    return (*label,kind,pack(h),pack(s),b.choose(h),b.choose(s),pack(original),int(equal),int(fees),
            pack(x),pack(y),int(mask),int(count),int(strict),before.kind,
            altered.kind if equal else '.',before.total,altered.total if equal else '.',
            before.last,altered.last if equal else '.',compare(altered,before) if equal else '.')


def clones(o):
    b = o.bed
    normal_groups = defaultdict(list)
    selected = list(labels(o))
    selected_next = {b.day(h) for label,h in selected}
    total = 0
    for s in product(*(range(0,b.max+1,d) for d in level(b))):
        total += 1
        z = b.day(s)
        if z in selected_next:
            normal_groups[z].append(s)
    assert total==40625
    slow = EDGES.index(b.slow)
    for key,h in selected:
        candidates = normal_groups[b.day(h)]
        rows = []
        equal = 0
        for s in candidates:
            if s==h or wet(h)!=wet(s) or b.choose(h)!=b.choose(s):
                continue
            equal += 1
            if sum(s)==sum(h):
                rows.append(clone_row(b,key,h,s,'budget'))
        passed = (*key,total,equal,len(rows),sum(r[15] for r in rows))
        for n in range(1,b.max+1):
            if h[slow]==n:
                continue
            s = h[:slow]+(n,)+h[slow+1:]
            rows.append(clone_row(b,key,h,s,'slow'))
        yield passed,rows


def changes(o):
    b = o.bed
    for key,h in labels(o):
        tr = b.roll(b.day(h,True))
        actual = loss(tr)
        for i,s in enumerate(tr.states):
            choices = [j for j in b.price(s) if j!=tr.moves[i]]
            intact = int(all(service(x)!='-' for x in tr.states[:i+1]))
            for j in choices or ['-']:
                front = (*key,i+1,int(i>=tr.mu),pack(s),service(s),tr.moves[i],
                         j,intact,actual.kind)
                if j=='-':
                    yield (*front,'.','.','.','.','.','.')
                    continue
                tail = b.roll(b.step(s,j))
                seen = tr.states[:i+1]+tail.states
                word = tr.moves[:i]+j+tail.moves
                altered = loss(Trace(seen,word,i+1+tail.mu))
                yield (*front,altered.kind,altered.stable,altered.total,altered.last,
                       altered.rate,encode(tail))


def tables():
    matched,totals,bits,tags,actions = [],[],[],[],[]
    for o in roots():
        for cell,rows in matching(o):
            totals.append(cell)
            matched.extend(rows)
        for tag,rows in clones(o):
            tags.append(tag)
            bits.extend(rows)
        actions.extend(changes(o))
    assert len(tags)==81
    return {'denied.tsv':tsv(PICK,matched),'amount.tsv':tsv(BINS,totals),
            'filters.tsv':tsv(FILTER,tags),'clones.tsv':tsv(STORE,bits),
            'switch.tsv':tsv(SWITCH,actions)}
