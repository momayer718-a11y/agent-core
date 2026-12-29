"""Cross-check all shifted intervals by direct integer balances and scalar calendars."""
from collections import Counter
from itertools import combinations, permutations, product

from calendar_check import Diary, lookup, orders, rows


def prefixes(n,m):
    alphabet = orders(n)
    maps = []
    for a in permutations('01'):
        for b in permutations('2345'[:n-2]):
            perm = a+b
            maps.append({job:''.join(sorted(perm[int(x)] for x in job)) for job in alphabet})
    seen = set()
    for word in product(alphabet,repeat=m):
        if word in seen:
            continue
        names = {tuple(d[e] for e in word) for d in maps}
        seen.update(names)
        yield word,len(names)
    assert len(seen)==len(alphabet)**m


def runner(n,L,shock,account,h,q):
    """A scalar trajectory for one pattern of old threshold crossings."""
    cal = Diary(n,L,h,q)
    graph = cal.visible(account,shock)
    assert '01' not in lookup(n,graph)[1]
    tree = {():(account,graph,1,(),())}

    def run(word):
        if word not in tree:
            parent,old,t,prices,access = run(word[:-1])
            path,price = lookup(n,old)[0][word[-1]]
            today = shock+len(word)
            new = parent.copy()
            for e in path:
                new[e] = new.get(e,0)+(1 << (today+2*L))
            graph = cal.visible(new,today)
            reach = lookup(n,graph)[1]
            t = t if '01' in reach else len(word)+1
            tree[word] = new,graph,t,prices+(price,),access+(reach,)
        return tree[word]
    return run


def audit(n,m):
    """Only a repeated pre-challenge edge can distinguish either window.

    Scan every repeat threshold. The original account is propagated along
    the actual tree of first-window orders, using no future-word masks.
    Read the threshold crossings from the full post-closure account.
    """
    L = m+1
    q = 1 << (5*L)
    r = 2*L+1
    shock = r+L
    cal = Diary(n,L,q,q)
    jobs = orders(n)
    # New orders alone are sufficient iff their raw endpoints span 01.
    candidates = {f for f in product(jobs,repeat=m)
                  if '01' not in lookup(n,frozenset(f))[1]}
    out,shifts = Counter(),Counter()
    # Patterns with exactly k distinct orders. Each support is priced once.
    onto = {k:[w for w in product(range(k),repeat=m) if len(set(w))==k]
            for k in range(1,m+1)}
    for p,weight in prefixes(n,m):
        cal.h = q
        initial = ['01']+['']*m+['01']+list(p)
        book = cal.run({},-2*L,initial)[0]
        if '01' in lookup(n,cal.visible(book,0))[1]:
            continue
        normal = cal.run(book,0,['01'])[0]
        reset = cal.run({},r,['01']+list(p))[0]
        levels = {}
        for e,raw in reset.items():
            if e=='01':
                continue
            age = raw.bit_length()-1
            b = ((raw*q) >> age)-q
            if b:
                levels.setdefault(b,[]).append((e,age))

        def suffixes(prior,prefix,day,depth,h,t):
            cal.h = h
            paths,links = lookup(n,cal.visible(prior,day-1))
            if depth==0:
                if prefix in candidates and '01' in links:
                    yield prefix,prior,t
                return
            if '01' not in links:
                t = day
            mark = 1 << (day+2*L)
            for job in jobs:
                new = prior.copy()
                for e in paths[job][0]:
                    new[e] = new.get(e,0)+mark
                yield from suffixes(new,prefix+(job,),day+1,depth-1,h,t)

        for level,markers in levels.items():
            runs,novel,per_set = {},{},{}
            for f,first,orig in suffixes(book,(),1,m,level+1,0):
                cal.h = level+1
                second = cal.run(normal,1,f)[0]
                # Full balances for the two worlds at the common second test.
                # The calendar already verified a common reopening from zero.
                a = {e:reset.get(e,0)+first.get(e,0) for e in reset.keys() | first.keys()}
                b = {e:reset.get(e,0)+second.get(e,0) for e in reset.keys() | second.keys()}
                xa,xb = (tuple(((account[e]*q) >> t)-q for e,t in markers)
                         for account in (a,b))
                cuts = sorted({level,*xa,*xb})
                assert level < cuts[1] <= cuts[-1] < level+(q >> L)
                for low,high in zip(cuts,cuts[1:]):
                    shape = tuple(x>=high for x in xa),tuple(x>=high for x in xb)
                    for flag,account in zip(shape,(a,b)):
                        if flag not in runs:
                            runs[flag] = runner(n,L,shock,account,high,q)
                    ra,rb = (runs[flag] for flag in shape)
                    ta,tb = ra(f)[2],rb(f)[2]
                    assert ta<=orig and tb<=orig
                    if (ta,tb)!=(orig,orig):
                        shifts[low,high,orig,ta,tb] += weight
                    if shape[0]==shape[1]:
                        continue
                    scale = weight*(high-low)
                    earlier = ta<tb
                    out['replay_better'] += scale*earlier
                    out['replay_worse'] += scale*(ta>tb)
                    allowed = tuple(sorted(set(jobs)-set(p)-set(f)))
                    if (shape,allowed) not in novel:
                        sums = [0,0,0]
                        for k in range(1,min(m,len(allowed))+1):
                            for letters in combinations(allowed,k):
                                if (shape,letters) not in per_set:
                                    win = lose = paid = 0
                                    for indices in onto[k]:
                                        word = tuple(letters[i] for i in indices)
                                        u,prices,access = ra(word)[2:]
                                        v,bills,links = rb(word)[2:]
                                        win += u<v
                                        lose += u>v
                                        if u<v and any(x>y for x,y in zip(prices,bills)):
                                            paid += not any((j-i)-{'01'} for i,j in zip(access,links))
                                    per_set[shape,letters] = win,lose,paid
                                for j,val in enumerate(per_set[shape,letters]):
                                    sums[j] += val
                        novel[shape,allowed] = sums
                    up,down,pay = novel[shape,allowed]
                    out['better'] += scale*up
                    out['worse'] += scale*down
                    out['better_but_paid_without_loss'] += scale*pay
                    out['better_twice'] += scale*earlier*up
                    out['sign_switch_history'] += scale*bool(up and down)
    assert shifts=={(z['low'],z['high'],z['reset'],z['experienced'],z['control']):z['words']
                    for z in rows('season_shifts') if (z['n'],z['m'])==(n,m)}
    season = next(z for z in rows('season') if (z['n'],z['m'])==(n,m))
    checks = next(z for z in rows('transfer') if (z['n'],z['m'])==(n,m))
    for key in ('better','worse'):
        assert out['replay_'+key]==season[key],(n,m,key,out,season)
    for key in ('better','worse','better_but_paid_without_loss','better_twice','sign_switch_history'):
        assert out[key]==checks[key],(n,m,key,out,checks)
    return out


if __name__=='__main__':
    for n in (4,5,6):
        for m in (2,3,4):
            print(n,m,audit(n,m),flush=True)
