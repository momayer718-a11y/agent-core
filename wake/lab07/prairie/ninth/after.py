"""Post hoc descriptions of the registered positives. No new interventions."""
from csv import DictReader
from shelter import (ROOT, END, EDGE, NAME, B, CHAINS, costs, bed, pack, track,
                     takeover, encode, Trace, tsv)

HEAD = ('table row H q chain slow j l t cut phase wet pre normal actual '
        'side_used back delivery through spill first_new new_path new_count shared_loop '
        'feedback new_late plain_possible strong plain_main plain_strong')


def events():
    for H in range(2,6):
        file_number = 0
        while (path:=ROOT/f'wind{H}_{file_number}.tsv').exists():
            with path.open() as f:
                for n,e in enumerate(DictReader(f,delimiter='\t'),1):
                    if e['main']=='1':
                        yield path.name,n,e
            file_number += 1


def history(e):
    H,q,c,j,l,t,cut,phase = (int(e[k]) for k in 'H q chain j l t cut phase'.split())
    step = bed(H,q,c,EDGE.index(e['slow']),int(e['wear']))
    price = tuple(3*v for v in costs(j,l,t))
    pre = track((3*H,)*6,price,step,active=True)
    before = track(pre.states[pre.mu+cut],price,step)
    eve = before.states[before.mu+phase]
    assert pack(eve)==e['before']
    h = step(eve,-1)
    actual = track(h,price,step)
    assert encode(actual)==e['beta']
    return price,pre,before,actual


def origin(e,normal,k):
    H,q,no,phase = (int(e[v]) for v in ['H','q','chain','phase'])
    order = CHAINS[no]
    size = len(normal.states)-normal.mu
    for back in range(1,size+1):
        at = normal.mu+(phase-back)%size
        m = normal.moves[at]
        s = normal.states[at]
        senders = []
        for i in B[m]:
            if abs(order.index(i)-order.index(k))==1:
                wear = int(e['wear']) if EDGE[i]==e['slow'] else 3
                if s[i]+3*q-wear>=3*H+6:
                    senders.append(EDGE[i])
        if senders or k in B[m]:
            return back,NAME[m],int(k in B[m]),''.join(senders) or '-'
    raise AssertionError('Positive residual without a source in a repeating cycle')


def table():
    found = []
    for name,n,e in events():
        r,pre,normal,post = history(e)
        old = set(pre.moves+normal.moves)
        h = post.states[0]
        side, = [i for i in range(4) if h[i]]
        assert EDGE[side]==e['slow'] and e['wear']=='1'
        near = END[int(e['chain'])]
        assert side!=near and side%2==near%2
        last = origin(e,normal,side)
        first_new = next(i for i,m in enumerate(post.moves,1) if m not in old)
        new = post.moves[first_new-1]
        assert first_new<int(e['first']) and set(B[new])=={side,near}
        used = sum(m==new for m in post.moves)
        same = bool(set(normal.states[normal.mu:]) & set(post.states[post.mu:]))
        begin = int(e['stable'])-1
        tail = Trace(post.states[begin:],post.moves[begin:],post.mu-begin)
        feedback = takeover(tail,r)
        late = new in post.moves[post.mu:]
        H,q = int(e['H']),int(e['q'])
        delay = (3*H+6-h[5]+3*q-4)//(3*q-3)
        feasible = h[side]>3*delay
        found.append((name,n,*(e[k] for k in 'H q chain slow j l t cut phase'.split()),
                      pack(h),encode(pre),encode(normal),encode(post),
                      int(any(side in B[m] for m in old)),*last,first_new,NAME[new],
                      used,int(same),int(feedback),int(late),int(feasible),
                      e['strong'],e['plain_main'],e['plain_strong']))
    assert len(found)==24
    return tsv(HEAD,found)


def dosage():
    # Re-index existing failures only. A pair does not imply identical prehistories.
    from collections import Counter
    pairs = {q:Counter() for q in (3,4,5)}
    by = 'H chain slow wear j l t cut phase before old'.split()
    for H in range(2,6):
        matched = {}
        i = 0
        while (file:=ROOT/f'wind{H}_{i}.tsv').is_file():
            with file.open() as f:
                for e in DictReader(f,delimiter='\t'):
                    q = int(e['q'])
                    key = tuple(e[k] for k in by)
                    assert (q,key) not in matched
                    outcome = 'R' if e['stable']!='0' else 'F' if e['first']!='0' else 'N'
                    hit = int(e['main'])
                    if (q-1,key) in matched:
                        past,pos = matched[q-1,key]
                        sums = pairs[q-1]
                        sums['pairs'] += 1
                        sums[past+outcome] += 1
                        sums['lose_main'] += pos and not hit
                        sums['gain_main'] += hit and not pos
                        sums['hold_main'] += hit and pos
                    matched[q,key] = outcome,hit
            i += 1
    fields = 'pairs NN NF NR FN FF FR RN RF RR lose_main gain_main hold_main'
    return tsv('lower higher '+fields,[(q,q+1,*(pairs[q][k] for k in fields.split()))
                                       for q in pairs])
