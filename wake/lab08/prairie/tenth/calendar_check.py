"""Independent check. Full calendar, complete costs, exact additive deposits."""
from collections import Counter
from itertools import combinations, product
from functools import cache
from csv import DictReader
from pathlib import Path


def rows(file):
    with Path(file+'.csv').open(encoding='utf8') as data:
        for row in DictReader(data):
            yield {k: int(v) if k not in ('P','F','N','event','effect','group','sample','order','replay','available')
                   else v for k,v in row.items()}


@cache
def lookup(n, graph):
    inf = n*n+1
    fare = [[inf]*n for _ in range(n)]
    way = [[frozenset()]*n for _ in range(n)]
    for i in range(n):
        fare[i][i] = 0
    for i,j in combinations(range(n),2):
        edge = str(i)+str(j)
        fare[i][j] = fare[j][i] = 1 if edge in graph else n
        way[i][j] = way[j][i] = frozenset((edge,))
    for k in range(n):
        for i in range(n):
            for j in range(n):
                v = fare[i][k]+fare[k][j]
                if v < fare[i][j]:
                    fare[i][j] = v
                    way[i][j] = way[i][k] | way[k][j]
    trips = {str(i)+str(j): (way[i][j],fare[i][j]) for i,j in combinations(range(n),2)}
    trips[''] = frozenset(), 0
    return trips, frozenset(k for k,(_,c) in trips.items() if 0 < c < n)


class Diary:
    # Deposits on date t stay as 2^(t+2L), without shifting or truncation.
    def __init__(self,n,L,h,q):
        self.n,self.L,self.h,self.q = n,L,h,q
        self.floor = 0

    def visible(self, account, day):
        graph = set()
        for edge, raw in account.items():
            level = ((raw*self.q << self.L) >> (day+2*self.L))-self.q
            if level >= self.h:
                graph.add(edge)
            elif level > self.floor:
                self.floor = level
        return frozenset(graph)

    def run(self, account, begin, orders):
        ledger = account.copy()
        graph = self.visible(ledger,begin-1)
        log = []
        for day, job in enumerate(orders,begin):
            route, paid = lookup(self.n,graph)[0][job]
            for edge in route:
                ledger[edge] = ledger.get(edge,0)+(1 << (day+2*self.L))
            graph = self.visible(ledger,day)
            log.append((route,paid,graph,lookup(self.n,graph)[1]))
        return ledger,log

    def replay(self,p,f,closure=False,new=None,verbose=False):
        L,n = self.L,self.n
        m = L-1
        assert len(p)==len(f)==m
        orders = ['01']+['']*m+['01']+list(p)
        start, _ = self.run({},-2*L,orders)
        fail, _ = self.run(start,0,[''])
        if '01' in lookup(n,self.visible(fail,0))[1]:
            return 'unbroken',{}
        a,x = self.run(fail,1,f)
        if '01' not in x[-1][3]:
            return 'unrecovered',{}
        if '01' in self.run({},1,f)[1][-1][3]:
            return 'fresh_enough',{}
        b,y0 = self.run(start,0,['01']+list(f))
        y = y0[1:]
        assert '01' in y[-1][2] and '01' not in lookup(n,y[-1][2]-{'01'})[1]
        r = L if not closure else L+closure
        if closure:
            for d in (a,b):
                assert not self.run(d,L,['']*closure)[1][-1][2]
        c,u = self.run(a,r,['01']+list(p))
        d,v = self.run(b,r,['01']+list(p))
        routes = all(q[0]==z[0] for q,z in zip(u[1:],v[1:]))
        same = routes and all(q[1]==z[1] for q,z in zip(u[1:],v[1:]))
        if closure:
            assert u==v
        gate = 1
        if u[-1][3]==v[-1][3]:
            gate = 2
            if [z[1] for z in u[1:]]==[z[1] for z in v[1:]]:
                gate = 3+int(u[-1][2]==v[-1][2])
        score = {'same_routes':int(routes),'deepest':gate}
        future = list(f if new is None else new)
        for book in (c,d):
            regular = self.run(book,r+L,['01']+future)[1]
            assert all('01' in z[3] for z in regular)
        ea,cl = (self.run(book,r+L,['']+future)[1] for book in (c,d))
        def tau(log):
            t = len(log)
            while t and '01' in log[t-1][3]:
                t -= 1
            return t
        score.update(experienced=tau(ea),control=tau(cl))
        if not closure and same:
            for mark,book in (('e',c),('c',d)):
                for blank in (0,1):
                    cleared = {e:z & -(1 << (r+2*L+blank)) for e,z in book.items()}
                    cleared_log = self.run(cleared,r+L,['']+future)[1]
                    key = 'drop_return_both' if blank else 'drop_old_'+mark
                    val = tau(cleared_log)
                    assert score.setdefault(key,val)==val
        elif closure:
            clean, routine = self.run({},r,['01']+list(p))
            assert routine == u
            reset = self.run(clean,r+L,['']+future)[1]
            if new is None:
                assert reset[1:] == x and '01' not in reset[0][3]
                assert tau(x)+1==tau(reset)
            score['reset'] = tau(reset)
            # The old 01 balance cannot affect a seasonal rematch.
            # Keep it, exchange the foreign deposits, and check the outcome.
            for own,other,reference in ((c,d,cl),(d,c,ea)):
                mix = dict(other)
                mix['01'] = own['01']
                assert self.run(mix,r+L,['']+future)[1]==reference
        for key,g,h in [('first',x,y),('return',u[:1],v[:1]),
                        ('routine',u[1:],v[1:]),('second',ea[1:],cl[1:])]:
            diffs = [w[1]-z[1] for w,z in zip(g,h,strict=True)]
            score[key+'_more'] = sum(k for k in diffs if k>0)
            score[key+'_less'] = -sum(k for k in diffs if k<0)
        score['loss_days'] = sum(len(z[3]-w[3]-{'01'}) for w,z in zip(ea,cl))
        score['gain_days'] = sum(len(w[3]-z[3]-{'01'}) for w,z in zip(ea,cl))
        if verbose:
            for t,g,h in ((1,x,y),(r,u,v),(r+L,ea,cl)):
                for day,(i,j) in enumerate(zip(g,h),t):
                    print(day,*[(' '.join(sorted(z[0])),z[1],' '.join(sorted(z[2])),
                                  int('01' in z[3])) for z in (i,j)])
        if not same:
            return 'different_trips',score
        if any(i[3]!=j[3] for i,j in zip(u,v)):
            return 'different_access',score
        return 'matched',score


def witnesses():
    checked = 0
    for name in ('examples','long_examples','fade_examples','season_examples','transfer_examples'):
        for row in rows(name):
            n,m = row['n'],row['m']
            season = 'high' in row
            new = row['N'].split() if 'N' in row else None
            if new:
                assert not set(new).intersection((row['P']+' '+row['F']+' 01').split())
            unit = 1 << (5*(m+1)) if season else 16
            for h in ([row['low']+1,row['high']] if season else [row.get('k',16)]):
                tag,res = Diary(n,m+1,h,unit).replay(row['P'].split(),row['F'].split(),
                                                     m+2 if season else False,new)
                assert res and (not (season or 'k' in row) or tag=='matched')
                for k,v in res.items():
                    if k in row:
                        assert v==row[k], (name,row,k,v)
                if season and res['experienced'] != res['control']:
                    step = unit >> (m-1)
                    b = h // step * step
                    # Lengthen the common closure. Keep the corresponding
                    # position inside the shrinking critical interval.
                    for gap in (1,6):
                        d = Diary(n,m+1,(b<<gap)+h-b,unit<<gap)
                        _,later = d.replay(row['P'].split(),row['F'].split(),m+2+gap,new)
                        assert later == res
                checked += 1
    return checked


def orders(n):
    return tuple(str(i)+str(j) for i,j in combinations(range(n),2) if (i,j)!=(0,1))


def small_counts():
    """No relabelling, no timing shortcuts, no packed futures."""
    count = 0
    for n,m in ((4,2),(4,3),(4,4),(5,2),(5,3),(6,2)):
        first = next(t for t in rows('first' if m<4 else 'longer')
                     if (t['n'],t['m'])==(n,m))
        joint = {(t['gate'],t['experienced'],t['control']):t['cases']
                 for t in rows('times' if m<4 else 'long_times')
                 if (t['n'],t['m'])==(n,m)}
        found,groups = Counter(),Counter()
        ref = Diary(n,m+1,16,16)
        for jobs in product(orders(n),repeat=2*m):
            tag,rec = ref.replay(jobs[:m],jobs[m:])
            count += 1
            found['strict' if rec else tag] += 1
            if rec:
                for g in range(1,rec['deepest']+1):
                    groups[g,rec['experienced'],rec['control']] += 1
        assert groups==joint and sum(found.values())==first['total']
        for k in ('unbroken','unrecovered','fresh_enough','strict'):
            assert found[k]==first[k]
    for t in rows('fade'):
        n,m,k = t['n'],t['m'],t['k']
        if n!=4:
            continue
        ref = Diary(n,m+1,k,16)
        found,groups = Counter(),Counter()
        fields = ('experienced','control','drop_old_e','drop_old_c','drop_return_both')
        for jobs in product(orders(n),repeat=2*m):
            tag,rec = ref.replay(jobs[:m],jobs[m:])
            count += 1
            found[tag] += 1
            if tag=='matched':
                groups[tuple(rec[c] for c in fields)] += 1
        for key in ('unbroken','unrecovered','fresh_enough','different_trips','different_access','matched'):
            assert t[key]==found[key]
        assert groups=={tuple(z[c] for c in fields):z['cases'] for z in rows('remove')
                        if (z['n'],z['m'],z['k'])==(n,m,k)}
    return count
