"""Six support channels. The route graph and the contact graph are different."""
from itertools import permutations, product
from collections import Counter, namedtuple
from functools import cache
from load import tsv

B = ((0,2), (1,3), (0,4,3), (1,4,2), (5,))
A = ((4,), (0,1), (2,3), (0,5,3), (2,5,1))
NAME = 'LRPQI'
SERVICE = 'XUDVW'
EDGE = 'abcdxe'
COORD = (-5,-3,-1,1,3,5)
PARAM = list(product(COORD,COORD,range(13)))
RINGS = [(4,)+p for p in permutations((0,1,2,3,5)) if p[0] < p[-1]]
assert len(RINGS) == 60
NEVER = 100000
Trace = namedtuple('Trace', 'states moves mu')
SUMMARY = ('bases admit cuts takes missed held delayed loss gone flicker hard dry '
           'old_open old_impossible flat_never fresh strict strong x_ever x_late novel '
           'rewet_no_x flat_beats live_old_failure')
FIELDS = ('H q ring j l t cut phase before old beta first stable flat_at flat_stable '
          'open_old old_at probe fresh clock rebound xever xlate restored novel strong')


def costs(j,l,t):
    u,v = 10*j+1,10*l+3
    a,b,c,d = max(-u,0),max(u,0),max(v,0),max(-v,0)
    # Subtract 2H from every B path. All entries here are in tenths.
    return (a+c,b+d,a+d,b+c,10*t+5)


def contact(order):
    return tuple((order[order.index(i)-1],order[(order.index(i)+1)%6]) for i in range(6))


def text(h):
    return ''.join(map(str,h))


def word(seq):
    return ''.join(NAME[k] if k>=0 else '-' for k in seq)


def encode(tr):
    return word(tr.moves[:tr.mu])+'|'+word(tr.moves[tr.mu:])


def miss(s):
    return tuple(max(z-1,0) for z in s)


@cache
def service(s):
    return ''.join(key for key,p in zip(SERVICE,A) if all(s[i] for i in p))


@cache
def variable(h):
    a,b,c,d,x,e = (v*10 if v else NEVER for v in h)
    return (a+c,b+d,a+x+d,b+x+c,e)


def choose(h,r,flat=False):
    if flat:
        h = tuple(int(bool(z)) for z in h)
    a,b,c,d,e = variable(h)
    a += r[0]
    b += r[1]
    c += r[2]
    d += r[3]
    e += r[4]
    v = min(a,b,c,d,e)
    if v >= NEVER:
        return -1
    return 0 if a==v else 1 if b==v else 2 if c==v else 3 if d==v else 4


def weather(H,q,neighbors):
    # Cache only within one material and contact graph, for all demand prices.
    @cache
    def advance(h,j,active=False,spill=True):
        route = B[j] if j>=0 else ()
        w = [max(0,v-1+q*((i in route)+(active and i==4))) for i,v in enumerate(h)]
        body = [min(H,z) for z in w]
        if spill:
            for i,z in enumerate(w):
                amount = (z-H)//2
                if amount>0:
                    a,b = neighbors[i]
                    body[a] = min(H,body[a]+amount)
                    body[b] = min(H,body[b]+amount)
        return tuple(body)
    return advance


def track(h,r,advance,active=False,flat=False,spill=True):
    seen,moves = {},[]
    while h not in seen:
        seen[h] = len(moves)
        j = choose(h,r,flat)
        if active and (not h[4] or j in (2,3,-1)):
            return None
        moves.append(j)
        h = advance(h,j,active,spill)
    return Trace(list(seen),moves,seen[h])


def takeover(tr,r):
    if not all(h[4] for h in tr.states):
        return False
    steps = set(tr.moves[tr.mu:])
    if not steps & {2,3} or not steps & {0,1,4}:
        return False
    loop = tr.states[tr.mu:]
    low = min(h[4] for h in loop)
    high = max(h[4] for h in loop)
    for h in loop:
        L,R,P,Q,I = (z+c for z,c in zip(variable(h),r))
        go,skip = min(P,Q),min(L,R,I)
        if max(go,skip) < NEVER and go+10*(low-h[4]) < skip < go+10*(high-h[4]):
            return True
    return False


def dates(tr):
    ok = [bool(service(h)) for h in tr.states]
    first = next((i for i,a in enumerate(ok,1) if a),0)
    stable = 1+max((i for i,a in enumerate(ok,1) if not a),default=0) if all(ok[tr.mu:]) else 0
    return first,stable


def previous_only(h,old,advance):
    todo,seen = [(h,1)],{h}
    for s,when in todo:
        for j in sorted(old):
            if variable(s)[j] >= NEVER:
                continue
            z = advance(s,j)
            if service(z):
                return when+1
            if z not in seen:
                seen.add(z)
                todo.append((z,when+1))
    return 0


def rotations(h,seq,advance):
    answers = []
    for i in range(len(seq)):
        k,seen,s,ever = i,{},h,False
        while (s,k) not in seen:
            seen[s,k] = len(seen)
            ever |= bool(service(s))
            if variable(s)[seq[k]] >= NEVER:
                answers.append('b' if ever else 'B')
                break
            s = advance(s,seq[k])
            k = (k+1)%len(seq)
        else:
            loop = list(seen)[seen[s,k]:]
            ok = all(service(z) for z,j in loop)
            answers.append('R' if ok else 'F' if ever else 'N')
    return ''.join(answers)


def record(h,old,normal,post,r,advance,totals):
    first,stable = dates(post)
    totals['loss'] += 1
    totals['hard' if stable else 'flicker' if first else 'gone'] += 1
    totals['dry'] += post.moves[0]<0
    open_old = [m for m in sorted(old) if variable(h)[m] < NEVER]
    old_at = previous_only(h,old,advance)
    clock = rotations(h,normal.moves[normal.mu:],advance)
    assert old_at or set(clock) <= set('BN')
    assert dates(track(h,r,advance,spill=False)) == (0,0)
    flat,flat_stable = dates(track(h,r,advance,flat=True))
    fresh = set()
    probe = 0
    if first:
        fresh = set(post.moves[:first-1])-old-{-1}
        probe = next((i+1 for i,s in enumerate(post.states[:first-1])
                      if choose(s,r,True) != post.moves[i]),0)
    restored = service(post.states[stable-1]) if stable else ''
    novel = ''.join(s for s in restored if not any(
        s in service(z) for z in normal.states[normal.mu:]))
    strong = int(bool(stable and open_old and not old_at and fresh and not flat and probe))
    xever = any(s[4] for s in post.states)
    xlate = all(s[4] for s in post.states[post.mu:])
    if stable:
        flags = dict(old_open=open_old, old_impossible=not old_at, flat_never=not flat,
                     fresh=fresh, strict=probe, strong=strong, x_ever=xever, x_late=xlate,
                     novel=novel, rewet_no_x=not xever, live_old_failure=open_old and not old_at)
        totals.update(s for s,yes in flags.items() if yes)
    if flat_stable and not stable:
        totals['flat_beats'] += 1
    return (word(sorted(old)),encode(post),first,stable,flat,flat_stable,
            word(open_old) or '-',old_at,probe,word(sorted(fresh)) or '-',clock,
            service(post.states[first-1]) if first else '-',int(xever),int(xlate),
            restored or '-',novel or '-',strong)


def scan(H,q,number,order,candidates=PARAM):
    advance = weather(H,q,contact(order))
    summary,rows = Counter(),[]
    for j,l,t in candidates:
        r = costs(j,l,t)
        assert len({a%10 for a in r}) == 5
        summary['bases'] += 1
        pre = track((H,)*6,r,advance,active=True)
        if pre is None:
            continue
        summary['admit'] += 1
        for cut,h in enumerate(pre.states[pre.mu:]):
            summary['cuts'] += 1
            normal = track(h,r,advance)
            if not takeover(normal,r):
                continue
            summary['takes'] += 1
            old = set(pre.moves+normal.moves)
            for phase,z in enumerate(normal.states[normal.mu:]):
                summary['missed'] += 1
                failed = miss(z)
                post = track(failed,r,advance)
                if service(failed):
                    summary['held' if all(service(s) for s in post.states) else 'delayed'] += 1
                    continue
                detail = record(failed,old,normal,post,r,advance,summary)
                rows.append((H,q,number,j,l,t,cut,phase,text(z),*detail))
    assert summary['missed'] == summary['held']+summary['delayed']+summary['loss']
    assert summary['loss'] == summary['hard']+summary['gone']+summary['flicker']
    assert not (q == 2 and summary['hard'])
    advance.cache_clear()
    return tuple(summary[name] for name in SUMMARY.split()),rows


def tables(progress=None):
    result,counts = {},[]
    for H in range(2,9):
        part = []
        for q in range(2,7):
            for i,order in enumerate(RINGS):
                n,rows = scan(H,q,i,order)
                counts.append((H,q,i,''.join(EDGE[v] for v in order),*n))
                part.extend(rows)
        for start in range(0,len(part),12000):
            result[f'break{H}_{start//12000}.tsv'] = tsv(FIELDS,part[start:start+12000])
        if progress:
            progress(H,len(part))
    result['rings.tsv'] = tsv('H q ring order '+SUMMARY,counts)
    return result
