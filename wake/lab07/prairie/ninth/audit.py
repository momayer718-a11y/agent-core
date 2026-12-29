"""Independent route, stock and service checks for the preserved records."""
from functools import cache
from itertools import permutations, product
from pathlib import Path
from collections import Counter, deque
from csv import DictReader

ROOT = Path(__file__).resolve().parent
EDGES = ((0,1), (0,2), (1,3), (2,3), (1,2), (0,3))
SUPPLY = dict(L=(0,2), R=(1,3), P=(0,4,3), Q=(1,4,2), I=(5,))
TEST = dict(X=(4,), U=(0,1), D=(2,3), V=(0,5,3), W=(2,5,1))


def rows(name):
    with (ROOT/name).open() as f:
        yield from DictReader(f, delimiter='\t')


def pathlist(s,t,n):
    queue = [((s,),())]
    done = []
    for visited,edges in queue:
        if visited[-1] == t:
            done.append((len(edges), visited, edges))
            continue
        for j,(u,v) in enumerate(EDGES[:n]):
            if visited[-1] in (u,v):
                other = u+v-visited[-1]
                if other not in visited:
                    queue.append((visited+(other,),edges+(j,)))
    return [path for _,_,path in sorted(done)]


@cache
def routing(n):
    a = pathlist(1,2,n)
    b = pathlist(0,3,n)
    assert set(a) == {p for p in TEST.values() if max(p)<n}
    assert set(b) == {p for p in SUPPLY.values() if max(p)<n}
    return a,b


@cache
def service(h,k=1):
    # Independently join the components using every sufficiently thick edge.
    comp = [0,1,2,3]
    for (i,j),v in zip(EDGES,h):
        if v >= k:
            comp = [comp[j] if y == comp[i] else y for y in comp]
    return comp[1] == comp[2]


def possible(h,k=1):
    seq = [s for s,p in TEST.items() if max(p)<len(h) and min(h[i] for i in p)>=k]
    assert bool(seq) == service(h,k)
    return ''.join(seq) or '-'


def bill(h,offsets,paths,blind=False,scale=10):
    return {p:sum(offsets[i]+scale*(1 if blind else h[i]) for i in p)
            for p in paths if all(h[i] for i in p)}


def choose(prices):
    return min(prices,key=prices.get) if prices else ()


def roll5(h,H,q,p):
    z = list(h)
    for i in p:
        assert z[i]
        z[i] += q
    return tuple(max(0,min(H,v-1)) for v in z)


def word5(e,H,q,r,paths,flat):
    w = e['flat' if flat else 'actual']
    h = tuple(max(0,int(s)-1) for s in e['eve'])
    path = []
    for m in w:
        if m == '|':
            anchor = h
            continue
        assert h not in path
        path.append(h)
        p = choose(bill(h,r,paths,flat,1))
        assert SUPPLY.get(m,()) == p
        h = roll5(h,H,q,p)
    assert h == anchor
    return path,w.index('|')


def assess(live,mu):
    failures = [i+1 for i,x in enumerate(live) if not x]
    stable = 0 if any(i > mu for i in failures) else max([0]+failures)+1
    first = next((i+1 for i,x in enumerate(live) if x),0)
    kind = ('D' if failures else 'H') if live[0] else ('R' if stable else 'F' if first else 'N')
    return kind, first, stable


def original():
    ap,bp = routing(5)
    take = {(e['id'],e['cut']):e for e in rows('takes.tsv')}
    assert len(take)==1744
    counted = Counter()
    for e in rows('miss.tsv'):
        t = take[e['id'],e['cut']]
        H,q = int(t['H']),int(t['q'])
        r = tuple(int(t[z]) for z in 'abcd')+(0,)
        actual,mu = word5(e,H,q,r,bp,False)
        flat,m = word5(e,H,q,r,bp,True)
        for k,code in enumerate(e['grades'],1):
            if k>int(t['floor']):
                assert code=='.'
                continue
            status,first,stable = assess([service(z,k) for z in actual],mu)
            counted[status] += 1
            assert code == status
            if code not in 'NFR':
                continue
            assert (int(e['k']),int(e['first']),int(e['stable'])) == (k,first,stable)
            assert set(e['prior']) == set(possible(tuple(map(int,e['eve'])),k))
            result = possible(actual[stable-1],k) if stable else '-'
            assert set(result)==set(e['restored'])
            assert int(e['flat_at'])==assess([service(z,k) for z in flat],m)[2]
            word = t['normal'].split('|')[1]
            for j,expected in enumerate(e['replay']):
                i = (j+int(e['phase']))%len(word)
                state = actual[0]
                trail = {}
                while (state,i) not in trail:
                    trail[state,i] = service(state,k)
                    p = SUPPLY[word[i]]
                    if not all(state[z] for z in p):
                        result = 'B'
                        break
                    state = roll5(state,H,q,p)
                    i = (i+1)%len(word)
                else:
                    result = assess(list(trail.values()),list(trail).index((state,i)))[0]
                assert result == expected
    assert counted == Counter(H=28590,D=1264,N=90,F=466,R=4606)


def deposit(h,H,q,walk,neighbors,scale=1):
    """Count coats explicitly, then send overflow in pairs along contact links."""
    load = list(h)
    for p in walk:
        for j in p:
            assert h[j]>0
            load[j] += q
    pile = [max(0,n-scale) for n in load]
    arrival = [0]*len(h)
    for a,b in neighbors:
        arrival[b] += max(0,pile[a]-H)//2
        arrival[a] += max(0,pile[b]-H)//2
    return tuple(min(H,z+extra) for z,extra in zip(pile,arrival))


def roll6(H,q,r,points,h,active=False,blind=False):
    ap,bp = routing(6)
    trail,letters = {},[]
    inverse = {p:k for k,p in SUPPLY.items()}
    while h not in trail:
        trail[h] = len(trail)
        p = choose(bill(h,r,ap)) if active else ()
        fees = bill(h,r,bp,blind)
        b = choose(fees)
        if active:
            assert p==(4,) and 4 not in b
        if b:
            assert list(fees.values()).count(fees[b]) == 1
        letters.append(inverse.get(b,'-'))
        h = deposit(h,H,q,(p,b),points)
    k = trail[h]
    return list(trail), ''.join(letters[:k])+'|'+''.join(letters[k:]), k


def physical_price(H,j,l,t):
    u,v = 10*j+1,10*l+3
    return tuple(10*H+max(0,k) for k in (-u,u,v,-v))+(0,20*H+10*t+5)


def old_return(h,H,q,links,old):
    queue = deque([(h,1)])
    done = {h}
    while queue:
        x,n = queue.popleft()
        if service(x):
            return n
        for letter in old:
            path = SUPPLY[letter]
            if not all(x[i] for i in path):
                continue
            y = deposit(x,H,q,[path],links)
            if y not in done:
                done.add(y)
                queue.append((y,n+1))
    return 0


def check_loss(e,links):
    H,q,j,l,t,cut,phase = (int(e[k]) for k in 'H q j l t cut phase'.split())
    r = physical_price(H,j,l,t)
    pre,pw,pm = roll6(H,q,r,links,(H,)*6,True)
    normal,nw,nm = roll6(H,q,r,links,pre[pm+cut])
    old = set((pw+nw).replace('|',''))
    h = normal[nm+phase]
    assert ''.join(map(str,h))==e['before'] and old==set(e['old'])
    assert all(z[4] for z in normal)
    loop = normal[nm:]
    assert any(x in 'PQ' for x in nw[nm+1:]) and any(x in 'LRI' for x in nw[nm+1:])
    def probe(z,xx):
        prices = bill(z[:4]+(xx,z[5]),r,routing(6)[1])
        kinds = {4 in p for p in prices}
        return (4 in choose(prices)) if len(kinds)==2 else None
    assert any(len({probe(z,x[4]) for x in loop})==2 for z in loop)
    failed = deposit(h,H,q,[],links)
    assert not service(failed)
    normal2,word,mu = roll6(H,q,r,links,failed)
    other,_,v = roll6(H,q,r,links,failed,blind=True)
    assert word==e['beta']
    kind,first,stable = assess([service(z) for z in normal2],mu)
    _,arrival,end = assess([service(z) for z in other],v)
    assert (first,stable,arrival,end)==tuple(int(e[k]) for k in ['first','stable','flat_at','flat_stable'])
    assert (possible(normal2[first-1]) if first else '-')==e['rebound']
    assert (possible(normal2[stable-1]) if stable else '-')==e['restored']
    credited = {c for c in old if all(failed[i] for i in SUPPLY[c])}
    assert credited==set(e['open_old'].strip('-'))
    old_first = old_return(failed,H,q,links,old)
    assert old_first==int(e['old_at'])
    path = routing(6)[1]
    choice = next((i for i,z in enumerate(normal2[:max(0,first-1)],1)
                   if choose(bill(z,r,path))!=choose(bill(z,r,path,True))),0)
    fresh = set(word.replace('|','')[:max(0,first-1)])-old-{'-'}
    assert set(e['fresh'].strip('-'))==fresh and int(e['probe'])==choice
    assert int(e['strong'])==bool(stable and credited and not old_first and
                                  not arrival and fresh and choice)
    assert int(e['xever'])==any(z[4] for z in normal2)
    assert int(e['xlate'])==all(z[4] for z in normal2[mu:])
    left = set(e['restored'].strip('-'))
    for z in loop:
        left -= set(possible(z))
    assert left == set(e['novel'].strip('-'))
    assert not any(service(z) for z in roll6(H,q,r,(),failed)[0])
    assert int(e['flat_at'])==arrival
    return normal,nw,nm,normal2


def tiling(kind,expected):
    headers = 'bases admit cuts takes missed held delayed loss gone flicker hard dry old_open old_impossible flat_never fresh strict strong x_ever x_late novel rewet_no_x flat_beats live_old_failure'.split()
    orders,counted = {},Counter()
    cells = {}
    first_q = 2 if kind=='ring' else 3
    n = 60 if kind=='ring' else 360
    for e in rows(kind+'s.tsv'):
        index = int(e[kind])
        H,q = int(e['H']),int(e['q'])
        assert ''.join(sorted(e['order']))=='abcdex'
        order = tuple('abcdxe'.index(k) for k in e['order'])
        assert orders.setdefault(index,order)==order
        assert (H,q,index) not in cells
        cell = {k:int(e[k]) for k in headers}
        assert 468==cell['bases']>=cell['admit']
        assert cell['cuts']>=cell['takes']
        assert cell['missed']==cell['held']+cell['delayed']+cell['loss']
        assert cell['loss']==cell['gone']+cell['flicker']+cell['hard']
        cells[H,q,index] = cell
        counted.update(cell)
    assert set(cells)==set(product(range(2,9),range(first_q,7),range(n)))
    assert tuple(counted[k] for k in headers)==expected, counted
    links = {}
    for i,order in orders.items():
        z = order+order[:1] if kind=='ring' else order
        links[i] = tuple(zip(z,z[1:]))
    assert len({frozenset(frozenset(edge) for edge in p) for p in links.values()})==n
    return links,cells


def read_cases(kind):
    for H in range(2,9):
        suffix = 0
        line = 0
        label = 'break' if kind=='ring' else 'line'
        while (ROOT/f'{label}{H}_{suffix}.tsv').exists():
            for e in rows(f'{label}{H}_{suffix}.tsv'):
                assert int(e['H'])==H
                line += 1
                yield (H,line),e
            suffix += 1


def inspect(kind,expected,full=False):
    links,cells = tiling(kind,expected)
    recount = {}
    selected = 0
    unique = set()
    for (H,line),e in read_cases(kind):
        q,no = int(e['q']),int(e[kind])
        key = (H,q,no)+tuple(int(e[k]) for k in ['j','l','t','cut','phase'])
        assert key not in unique
        unique.add(key)
        v = recount.setdefault((H,q,no),Counter())
        v['loss'] += 1
        first,stable = int(e['first']),int(e['stable'])
        v['hard' if stable else 'flicker' if first else 'gone'] += 1
        v['dry'] += e['beta'].replace('|','')[0]=='-'
        v['flat_beats'] += bool(not stable and int(e['flat_stable']))
        if stable:
            old = e['open_old']!='-'
            impossible = e['old_at']=='0'
            v.update(dict(old_open=old, old_impossible=impossible, flat_never=e['flat_at']=='0',
                          fresh=e['fresh']!='-', strict=e['probe']!='0', strong=int(e['strong']),
                          x_ever=int(e['xever']), x_late=int(e['xlate']), novel=e['novel']!='-',
                          rewet_no_x=e['xever']=='0', live_old_failure=old and impossible))
        if full or (stable and e['old_at']=='0') or line%53==1:
            check_loss(e,links[no])
            selected += 1
    for key,cell in cells.items():
        count = recount.get(key,Counter())
        assert all(count[k]==cell[k] for k in list(cell)[7:])
    return links,selected


def sensor_result(H,q,fees,links,h,reading):
    first = choose(bill(reading,fees,routing(6)[1]))
    after = deposit(h,H,q,[first],links)
    states,_,mu = roll6(H,q,fees,links,after)
    return assess([False]+[service(z) for z in states],mu+1)[1:]


def preset(h,H,q,links,order):
    trail = {}
    while h not in trail:
        trail[h] = service(h)
        best = next((SUPPLY[m] for m in order if all(h[i] for i in SUPPLY[m])),())
        h = deposit(h,H,q,[best],links)
    return assess(list(trail.values()),list(trail).index(h))


def init(e,links,kind):
    H,q,j,l,t = (int(e[k]) for k in 'H q j l t'.split())
    h = tuple(max(0,int(k)-1) for k in e['before'])
    return H,q,physical_price(H,j,l,t),links[int(e[kind])],h


def stocks(links,full=False):
    examples = dict(read_cases('ring'))
    expected = set()
    for e in rows('stocks.tsv'):
        key = int(e['H']),int(e['row'])
        if not full and e['e_only']=='.' and bool(int(e['stable']))==bool(int(e['thin_stable'])) and key[1]%53!=1:
            continue
        H,q,r,p,h = init(examples[key],links,'ring')
        assert tuple(map(int,e['state']))==h
        weak = tuple(min(1,v) for v in h)
        assert sensor_result(H,q,r,p,weak,weak)==tuple(int(e[k]) for k in ['thin_first','thin_stable'])
        if e['e_only']!='.':
            keep = (0,)*5+h[5:]
            assert e['e_only']=='1' and examples[key]['strong']=='1'
            assert choose(bill(h,r,routing(6)[1]))==(5,)
            assert deposit(h,H,q,[(5,)],p)==deposit(keep,H,q,[(5,)],p)
        _,first,stable = preset(h,H,q,p,'LRIPQ')
        assert (first,stable)==(int(e['fixed_first']),int(e['fixed_stable']))
        if q==2:
            assert not first
        else:
            assert stable and stable-1 <= 2*((H+q-1)//(q-1))
        if not full:
            continue
        distinct = {u for u in permutations(h) if u!=h and all(bool(a)==bool(b) for a,b in zip(u,h))}
        assert len(distinct)==int(e['variants'])
        expected.update((key,z) for z in distinct)
    assert not full or len(expected)==20669
    flips = Counter()
    for e in rows('exchange.tsv'):
        key = int(e['H']),int(e['row'])
        if not full and bool(int(e['A2']))==bool(int(e['AB2'])) and key[1]%53!=1:
            continue
        H,q,r,p,h = init(examples[key],links,'ring')
        z = tuple(map(int,e['swap']))
        if full:
            expected.remove((key,z))
        for label,physical,seen in [('A',h,h),('B',z,z),('AB',h,z),('BA',z,h)]:
            assert sensor_result(H,q,r,p,physical,seen)==(int(e[label+'1']),int(e[label+'2']))
        flips[bool(int(e['A2'])),bool(int(e['AB2']))] += 1
    assert not expected and flips[True,False]==6 and flips[False,True]==690


def batches(prefix):
    i = 0
    while (ROOT/f'{prefix}{i}.tsv').is_file():
        yield from rows(f'{prefix}{i}.tsv')
        i += 1


def choice_check(kind,links):
    from geometry import forecast
    specs = {}
    seen = {}
    for key,e in read_cases(kind):
        if int(e['q'])<3:
            continue
        H,q,r,p,h = init(e,links,kind)
        specs[key] = e
        seen.setdefault((H,q,r,p,h),key[1])
    moves = {}
    for entry in batches('move_'+kind):
        key = int(entry['H']),int(entry['row'])
        x = tuple(map(int,entry['wet']))
        assert x not in moves.setdefault(key,{})
        moves[key][x] = entry
    labels = [''.join(a)+'PQ' for a in permutations('LRI')]
    totals = Counter()
    signature = None
    for rec in batches('space_'+kind):
        key = int(rec['H']),int(rec['row'])
        e = specs.pop(key)
        H,q,r,p,h = init(e,links,kind)
        if signature != (H,q,p):
            signature = H,q,p
            memo = {}

        def query(x):
            if x not in memo:
                answer,priority = forecast(x,H,q,p)
                at = old_return(x,H,q,p,'ILRPQ')
                found = preset(x,H,q,p,priority)
                assert found[0]==answer and (answer!='N')==bool(at), (H,q,p,x)
                memo[x] = answer,priority,at
            return memo[x]
        best,ranking,at = query(h)
        totals[best] += 1
        assert int(rec['possible'])==at and h==tuple(map(int,rec['wet']))
        assert rec['orders'][labels.index(ranking)]==best
        assert set(rec['orders']) <= set(dict(R='NFR',F='NF',N='N')[best])
        assert not int(e['stable']) or best=='R'
        assert not int(e['first']) or best!='N'
        if key[1]%29==1 or rec['joint']=='1':
            assert ''.join(preset(h,H,q,p,l)[0] for l in labels)==rec['orders']
        valid = bill(h,r,routing(6)[1])
        opened = {k for k,v in SUPPLY.items() if v in valid}
        assert set(rec['menu'].strip('-'))==opened
        cold = []
        for letter in e['open_old'].strip('-'):
            x = tuple(v if i in SUPPLY[letter] else 0 for i,v in enumerate(h))
            cold.append(query(x)[2])
        assert rec['isolated']==(','.join(map(str,cold)) or '-')
        eligible = bool(cold and not any(cold) and int(e['stable']) and
                        e['fresh']!='-' and not int(e['old_at']))
        assert int(rec['joint'])==eligible
        if eligible:
            totals['joint'] += 1
        if valid:
            pick = choose(valid)
            assert SUPPLY[rec['choice']]==pick
            x = tuple(z if i in pick else 0 for i,z in enumerate(h))
            assert choose(bill(x,r,routing(6)[1]))==pick
            a,_,mu = roll6(H,q,r,p,x)
            _,first,stable = assess([service(z) for z in a],mu)
            assert first==int(rec['crop_first']) and stable==int(rec['crop_stable'])
        # A same-menu move keeps every currently usable path physically intact.
        unchanged = {i for path in valid for i in path}
        hidden = set(range(6))-unchanged
        bag = [h[i] for i in hidden]
        options = set()
        for perm in set(permutations(bag)):
            s = dict(zip(hidden,perm))
            x = tuple(s.get(i,z) for i,z in enumerate(h))
            if x!=h and not service(x) and valid==bill(x,r,routing(6)[1]):
                options.add(x)
        block = moves.pop(key,{})
        assert set(block)==options and len(block)==int(rec['moves'])
        bad = 0
        for x,f in block.items():
            assert int(f['twin'])==seen.get((H,q,r,p,x),0)
            early = query(x)[2]
            assert early==int(f['possible'])
            a,_,mu = roll6(H,q,r,p,x)
            _,first,stable = assess([service(z) for z in a],mu)
            assert first==int(f['first']) and stable==int(f['stable'])
            bad += not early
            totals['pairs'] += 1
        assert int(rec['worse'])==bad
    assert not specs and not moves
    return totals

RING = (982800,924291,1814943,226650,2316777,2238624,61280,16873,8191,983,7699,0,7699,56,28,80,5065,28,5934,5159,109,1765,2306,56)
CHAIN = (4717440,4423184,10299072,1647892,18796523,18379437,303176,113910,63367,10043,40500,0,40500,136,85,232,25187,40,32067,27502,1269,8433,30157,136)


def bounds(kind,links):
    from geometry import forecast
    detail = batches('space_'+kind)
    totals = Counter()
    for key,e in read_cases(kind):
        H,q = int(e['H']),int(e['q'])
        if q==2:
            continue
        row = next(detail)
        assert key==(int(row['H']),int(row['row']))
        h = tuple(max(0,int(k)-1) for k in e['before'])
        assert tuple(map(int,row['wet']))==h
        predicted,ranking = forecast(h,H,q,links[int(e[kind])])
        assert predicted==row['orders'][0 if ranking=='LRIPQ' else 4]
        assert bool(int(row['possible']))==(predicted!='N')
        assert not int(e['stable']) or predicted=='R'
        assert not int(e['first']) or predicted!='N'
        totals[predicted] += 1
        totals['pairs'] += int(row['moves'])
    assert next(detail,None) is None
    return totals
