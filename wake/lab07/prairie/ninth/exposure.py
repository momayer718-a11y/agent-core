"""Separate implementation of the unequal exposure checks, including currency and routing."""
from collections import Counter
from itertools import groupby, product
from audit import (ROOT, SUPPLY, rows, service, possible, assess, physical_price,
                   choose, bill, routing)


SLOTS = 'abcdxe'
ROUTE = {p:k for k,p in SUPPLY.items()}
KEY = 'H q chain slow wear j l t'.split()
SETS = ('bases admit cuts takes missed held delayed loss gone flicker hard dry old_open '
        'old_impossible flat_never fresh strict strong x_ever x_late novel rewet_no_x '
        'flat_beats live_old_failure feasible fixed_ok joint main both joint_strong '
        'normal_ok normal_gains normal_loses normal_main normal_both shifts matches').split()


def records():
    for H in range(2,6):
        index = 0
        while (ROOT/f'wind{H}_{index}.tsv').is_file():
            yield from rows(f'wind{H}_{index}.tsv')
            index += 1


def positions():
    found = {}
    for e in rows('chains.tsv'):
        a = e['order']
        if a[-1]=='e':
            a = a[::-1]
        if a[0]=='e' and a[1] in 'abcd':
            order = tuple(SLOTS.index(m) for m in a)
            found[e['chain']] = tuple(zip(order,order[1:]))
    assert len(found)==96
    return found


class Check:
    def __init__(self,e,contacts):
        self.H,self.q,j,l,t = (int(e[k]) for k in ['H','q','j','l','t'])
        self.links = contacts[e['chain']]
        self.tariff = tuple(3*z for z in physical_price(self.H,j,l,t))
        self.wear = tuple(int(e['wear']) if s==e['slow'] else 3 for s in SLOTS)
        self.ap,self.bp = routing(6)

    def wet(self,e):
        return tuple(max(0,int(x,16)-rate) for x,rate in zip(e['before'],self.wear))

    def after(self,h,walk,plain=False):
        bins = list(h)
        for path in walk:
            for i in path:
                assert h[i]
                bins[i] += 3*self.q
        for i,rate in enumerate(self.wear):
            bins[i] = max(0,bins[i]-(3 if plain else rate))
        cap = 3*self.H
        spare = []
        for x in bins:
            units = max(x//3-self.H,0)
            share,remainder = divmod(units,2)
            spare.append(share*3)
        out = [min(x,cap) for x in bins]
        for a,b in self.links:
            out[a] += spare[b]
            out[b] += spare[a]
        return tuple(min(v,cap) for v in out)

    def pick(self,h,mode):
        forced = mode=='flat'
        fees = bill(h,self.tariff,self.bp,forced,30 if forced else 10)
        if mode=='fixed':
            return next((SUPPLY[c] for c in 'LRIPQ' if SUPPLY[c] in fees),())
        b = choose(fees)
        if b:
            assert list(fees.values()).count(fees[b])==1
        return b

    def trajectory(self,h,mode='regular'):
        seen = {}
        word = []
        while h not in seen:
            seen[h] = len(seen)
            b = self.pick(h,mode)
            a = ()
            if mode=='pre':
                a = choose(bill(h,self.tariff,self.ap))
                assert a==(4,) and 4 not in b
            word.append(ROUTE.get(b,'-'))
            h = self.after(h,[a,b],mode=='plain')
        mu = seen[h]
        return list(seen),''.join(word),mu

    def earliest(self,h,letters='ILRPQ',plain=False):
        seen = {h}
        front = {h}
        day = 1
        while front:
            if any(service(s) for s in front):
                return day
            new = set()
            for s in front:
                for m in letters:
                    p = SUPPLY[m]
                    if min(s[i] for i in p)>0:
                        new.add(self.after(s,[p],plain))
            front = new-seen
            seen.update(front)
            day += 1
        return 0

    def outcome(self,h,mode='regular'):
        states,word,mu = self.trajectory(h,mode)
        return assess([service(z) for z in states],mu)

    def check_phase(self,e,h):
        pre,pw,m = self.trajectory((self.H*3,)*6,'pre')
        normal,nw,n = self.trajectory(pre[m+int(e['cut'])])
        assert all(z[4] for z in normal)
        assert set(nw[n:]) & set('LRI') and set(nw[n:]) & set('PQ')
        z = normal[n+int(e['phase'])]
        assert z==tuple(int(x,16) for x in e['before'])
        assert self.after(z,[])==h and not service(h)
        old = set(pw+nw)
        assert old==set(e['old'])
        levels = {s[4] for s in normal[n:]}
        def sensitive(s):
            choices = set()
            for x in levels:
                costs = bill(s[:4]+(x,)+s[5:],self.tariff,self.bp)
                if {4 in p for p in costs}=={True,False}:
                    choices.add(4 in choose(costs))
            return len(choices)==2
        assert any(sensitive(s) for s in normal[n:])
        assert len(nw)-n==len(e['clock'])
        for offset,letter in enumerate(e['clock']):
            s,k = h,offset
            seen = {}
            while (s,k) not in seen:
                seen[s,k] = service(s)
                p = SUPPLY[nw[n+k]]
                if not all(s[i] for i in p):
                    value = 'b' if any(seen.values()) else 'B'
                    break
                s = self.after(s,[p])
                k = (k+1)%(len(nw)-n)
            else:
                value = assess(list(seen.values()),list(seen).index((s,k)))[0]
            assert value==letter
        return old,normal[n:]

    def check(self,e,h):
        old,loop = self.check_phase(e,h)
        menus = bill(h,self.tariff,self.bp)
        paths = {ROUTE[p] for p in menus}
        assert paths==set(e['menu'].strip('-'))
        prior = paths & old
        assert prior==set(e['open_old'].strip('-'))
        flat,flat_first,flat_stable = self.outcome(h,'flat')
        assert flat_first==int(e['flat_at']) and flat_stable==int(e['flat_stable'])
        free = self.earliest(h)
        assert int(e['free'])==free
        assert self.outcome(h,'fixed')[0]==e['fixed']
        for plain in [False,True]:
            states,word,n = self.trajectory(h,'plain' if plain else 'regular')
            _,first,stable = assess([service(z) for z in states],n)
            prefix = 'plain_' if plain else ''
            assert first==int(e[prefix+'first']) and stable==int(e[prefix+'stable'])
            old_at = self.earliest(h,old,plain)
            assert old_at==int(e['plain_old' if plain else 'old_at'])
            fresh = set(word[:max(0,first-1)])-old-{'-'}
            assert fresh==set(e[prefix+'fresh'].strip('-'))
            single = []
            for c in e['open_old'].strip('-'):
                z = tuple(x if i in SUPPLY[c] else 0 for i,x in enumerate(h))
                single.append(self.earliest(z,plain=plain))
            joint = bool(stable and prior and not old_at and fresh and not any(single))
            assert int(e[prefix+'main'])==bool(joint and paths=={'I'})
            flat_at = flat_first
            if plain:
                # Use the same frozen one-layer readings but the new erosion rates.
                z,seen = h,set()
                flat_at = 0
                while z not in seen:
                    if service(z):
                        flat_at = 1
                        break
                    seen.add(z)
                    z = self.after(z,[self.pick(z,'flat')],True)
            change = next((i+1 for i,z in enumerate(states[:max(0,first-1)])
                           if self.pick(z,'flat')!=SUPPLY[word[i]]),0)
            assert int(e[prefix+'strong'])==bool(stable and prior and not old_at and
                                                  fresh and not flat_at and change)
            if plain:
                continue
            assert int(e['probe'])==change
            assert int(e['joint'])==joint
            assert e['isolated']==(','.join(map(str,single)) or '-')
            assert e['beta']==word[:n]+'|'+word[n:]
            assert e['rebound']==(possible(states[first-1]) if first else '-')
            assert e['restored']==(possible(states[stable-1]) if stable else '-')
            assert int(e['xever'])==any(s[4] for s in states)
            assert int(e['xlate'])==all(s[4] for s in states[n:])
            extra = set(e['restored'].strip('-'))
            for z in loop:
                extra -= set(possible(z))
            assert extra==set(e['novel'].strip('-'))
        if e['to']!='-':
            for dest,observed,best in zip(e['to'],e['shifted'],e['feasible'],strict=True):
                z = tuple(sum(h[:4]) if c==dest else 0 for c in 'abcd')+h[4:]
                assert self.outcome(z)[0]==observed
                assert self.outcome(z,'fixed')[0]==best
                assert bool(self.earliest(z))==(best!='N')


    def limit(self,h):
        if (h[0] and h[2]) or (h[1] and h[3]):
            return 'R'
        if not h[5]:
            return 'N'
        # Until the endpoint first wets its neighbor, e is the sole water route.
        near = self.links[0][1]
        remain = h[5]
        steps = 0
        while True:
            remain += 3*self.q-self.wear[5]
            steps += 1
            if remain>=3*self.H+6:
                break
            remain = min(3*self.H,remain)
        alive = [i for i in range(4) if i!=near and h[i]>steps*self.wear[i]]
        assert len(alive)<=1
        if not alive:
            return 'N'
        return 'R' if any({near,alive[0]}==set(SUPPLY[c]) for c in 'LR') else 'F'

    def quick(self,e,h,natural):
        assert not service(h)
        menu = set(e['menu'].strip('-'))
        old = set(e['old'])
        prior = menu & old
        assert set(e['open_old'].strip('-'))==prior
        assert menu=={ROUTE[p] for p in bill(h,self.tariff,self.bp)}
        assert e['fixed']==self.limit(h)
        assert (e['fixed']!='N')==bool(int(e['free']))
        assert not int(e['stable']) or e['fixed']=='R'
        assert not int(e['first']) or e['fixed']!='N'
        # Only an isolated two-slant route can reach the lateral ports on these chains.
        assert (prior=={'I'})==(e['isolated']=='0')
        joint = bool(int(e['stable']) and not int(e['old_at']) and
                     e['fresh']!='-' and prior=={'I'})
        assert int(e['joint'])==joint
        assert int(e['main'])==(joint and menu=={'I'})
        assert int(e['plain_main'])==bool(menu=={'I'} and prior and
                                           int(e['plain_stable']) and not int(e['plain_old'])
                                           and e['plain_fresh']!='-')
        assert int(e['strong'])==bool(prior and int(e['stable']) and not int(e['old_at'])
                                     and e['fresh']!='-' and not int(e['flat_at']) and int(e['probe']))
        movable = menu=={'I'} and any(h[:4])
        if not movable:
            assert all(e[a]=='-' for a in ['to','same','shifted','feasible'])
        else:
            source, = [SLOTS[i] for i,z in enumerate(h[:4]) if z]
            assert len(e['to'])==3 and set(e['to'])==set('abcd')-{source}
            for dest,note,result,best in zip(e['to'],e['same'],e['shifted'],e['feasible'],strict=True):
                z = tuple(sum(h[:4]) if c==dest else 0 for c in 'abcd')+h[4:]
                assert bool(int(note))==(z in natural)
                assert best==self.limit(z)
                assert result in dict(R='RFN',F='FN',N='N')[best]
                if int(e['main']) and dest==SLOTS[self.links[0][1]]:
                    assert best=='N'
        return Counter(loss=1,gone=int(e['first'])==0,
                       flicker=int(e['first'])!=0 and int(e['stable'])==0,
                       hard=int(e['stable'])!=0,dry=not menu,
                       old_open=bool(int(e['stable']) and prior),
                       old_impossible=bool(int(e['stable']) and not int(e['old_at'])),
                       flat_never=bool(int(e['stable']) and not int(e['flat_at'])),
                       fresh=bool(int(e['stable']) and e['fresh']!='-'),
                       strict=bool(int(e['stable']) and int(e['probe'])),
                       strong=int(e['strong']),
                       x_ever=bool(int(e['stable']) and int(e['xever'])),
                       x_late=bool(int(e['stable']) and int(e['xlate'])),
                       novel=e['novel']!='-',
                       rewet_no_x=bool(int(e['stable']) and not int(e['xever'])),
                       flat_beats=bool(not int(e['stable']) and int(e['flat_stable'])),
                       live_old_failure=bool(int(e['stable']) and prior and not int(e['old_at'])),
                       feasible=bool(int(e['free'])),fixed_ok=e['fixed']=='R',
                       joint=int(e['joint']),main=int(e['main']),
                       both=int(e['main'])*int(e['strong']),
                       joint_strong=int(e['joint'])*int(e['strong']),
                       normal_ok=bool(int(e['plain_stable'])),
                       normal_gains=bool(int(e['plain_stable']) and not int(e['stable'])),
                       normal_loses=bool(not int(e['plain_stable']) and int(e['stable'])),
                       normal_main=int(e['plain_main']),
                       normal_both=int(e['main'])*int(e['plain_main']),
                       shifts=len(e['to'].strip('-')),matches=e['same'].count('1'))


def check_tables(expected,full=False):
    links = positions()
    cells,totals = {},Counter()
    for e in rows('wind.tsv'):
        key = tuple(e[k] for k in KEY[:5])
        assert key not in cells
        v = {k:int(e[k]) for k in SETS}
        assert 468==v['bases']>=v['admit']
        assert v['cuts']>=v['takes']
        assert v['missed']==v['held']+v['delayed']+v['loss']
        cells[key] = v
        totals.update(v)
    assert tuple(totals[k] for k in SETS)==expected, totals
    assert set(cells)==set(product('2345','3456',links,SLOTS,'12'))
    detail = {}
    number = selected = 0
    last = None
    for key,block in groupby(records(),lambda e:tuple(e[k] for k in KEY)):
        series = list(block)
        lab = Check(series[0],links)
        natural = {lab.wet(e) for e in series}
        assert len({(e['cut'],e['phase']) for e in series})==len(series)
        assert last!=key
        last = key
        for e in series:
            number += 1
            h = lab.wet(e)
            detail.setdefault(key[:5],Counter()).update(lab.quick(e,h,natural))
            if full or int(e['joint']) or int(e['plain_main']) or int(e['strong']) or number%101==1:
                lab.check(e,h)
                selected += 1
    for key,v in cells.items():
        actual = detail.get(key,Counter())
        assert all(actual[k]==v[k] for k in SETS[7:]),(key,actual,v)
    assert number==totals['loss']
    return number,selected


def check_returns():
    # The 24 descriptive cases are derived after registration. Locate the last
    # replenishment by comparing each state to simple drying in the prior loop.
    contacts = positions()
    actual = {(e['table'],int(e['row'])):e for e in rows('returns.tsv')}
    assert len(actual)==24
    result = Counter()
    wanted = {}
    for table,n in actual:
        wanted.setdefault(table,set()).add(n)
    verified = set()
    for file,nums in wanted.items():
        for i,e in enumerate(rows(file),1):
            if i not in nums:
                continue
            verified.add((file,i))
            a = actual[file,i]
            assert e['main']=='1' and a['actual']==e['beta']
            lab = Check(e,contacts)
            h = lab.wet(e)
            survivor, = [v for v in range(4) if h[v]]
            assert e['slow']==SLOTS[survivor] and e['wear']=='1'
            assert h[survivor]==2*lab.H and h[5]==3*(lab.H-1)
            pre,p,m = lab.trajectory((3*lab.H,)*6,'pre')
            old,b,k = lab.trajectory(pre[m+int(e['cut'])])
            post,r,j = lab.trajectory(h)
            assert p[:m]+'|'+p[m:]==a['pre']
            assert b[:k]+'|'+b[k:]==a['normal']
            assert int(a['side_used'])==any(survivor in SUPPLY[z] for z in p+b)
            cycle = old[k:]
            phase = int(e['phase'])
            for age in range(1,len(cycle)+1):
                order = (phase-age)%len(cycle)
                before = cycle[order]
                after = cycle[(order+1)%len(cycle)]
                if after[survivor] > max(0,before[survivor]-lab.wear[survivor]):
                    break
            assert age==int(a['back'])==lab.H
            delivered = b[k+order]
            assert a['delivery']==delivered
            assert int(a['through'])==(survivor in SUPPLY[delivered])
            fed = set()
            for u,v in lab.links:
                if survivor in (u,v):
                    w = u+v-survivor
                    if w in SUPPLY[delivered] and before[w]+3*lab.q-lab.wear[w]>=3*lab.H+6:
                        fed.add(SLOTS[w])
            assert set(a['spill'].strip('-'))==fed
            assert (lab.H==2)==bool(fed)
            fresh = next(z for z in r if z not in p+b)
            assert fresh==a['new_path'] and r.index(fresh)+1==int(a['first_new'])
            assert r.count(fresh)==int(a['new_count'])
            assert int(a['new_late'])==(fresh in r[j:])
            assert int(a['shared_loop'])==bool(set(post[j:]) & set(cycle))
            active = all(s[4] for s in post[int(e['stable'])-1:])
            price_changes = False
            if active:
                for z in post[j:]:
                    options = {4 in lab.pick(z[:4]+(s[4],z[5]),'regular') for s in post[j:]}
                    price_changes |= len(options)>1
            changed = active and price_changes and bool(set(r[j:]) & set('PQ')) and bool(set(r[j:]) & set('LRI'))
            assert int(a['feedback'])==changed
            assert lab.outcome(h,'fixed')[0]=='R'
            full = dict(e)
            full['wear'] = '3'
            assert Check(full,contacts).outcome(h,'fixed')[0]=='R' and a['plain_possible']=='1'
            result.update(k for k,v in {
                'new_once':r.count(fresh)==1 and fresh not in r[j:],
                'new_late':fresh in r[j:], 'back':bool(int(a['shared_loop'])),
                'feedback':changed, 'lost_x':not any(z[4] for z in post),
                'unused':not int(a['side_used']), 'strong':int(e['strong']),
                'plain':int(e['plain_main']), 'both':int(e['plain_main']) and int(e['plain_strong'])
            }.items() if v)
    assert verified==set(actual)
    assert result==Counter(new_once=19,new_late=5,back=10,feedback=14,lost_x=5,
                           unused=13,strong=20,plain=8,both=4)
    return result

EXPECTED = (8626176,7819197,14175251,2246941,17735395,16806385,670067,258943,153272,57116,48555,0,48555,718,1679,850,10518,212,38608,33628,2094,9947,74485,718,158997,154454,718,24,20,212,42271,2271,8555,23,8,296433,8)
