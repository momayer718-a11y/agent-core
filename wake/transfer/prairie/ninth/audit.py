"""Independent check with vertex sets, forward sample histories and adjacencies."""
from collections import Counter, defaultdict
import csv
from itertools import permutations
import topology

SYMBOL = '0123456789A'


def word(vertices):
    return ''.join(SYMBOL[v] for v in vertices)


def decode(s):
    return tuple(int(c, 16) for c in s)


def read(data):
    return list(csv.DictReader(data.splitlines()))


def padded(adj, removed=None, cut=()):
    return tuple(frozenset(b for b in ns if removed not in (i,b)
                           and (i,b) not in cut and (b,i) not in cut)
                 for i,ns in enumerate(adj))


def wake(adj,e,r):
    return frozenset().union(*(adj[i] for i in e)) - e - r


class Orbit:
    def __init__(self,adj,e,r):
        seq = []
        seen = {}
        for t in range(129):
            pair = (frozenset(e),frozenset(r))
            if pair in seen:
                self.start = seen[pair]
                self.p = t-self.start
                self.seq = seq
                break
            seen[pair] = t
            seq.append(pair[0])
            e,r = wake(adj,e,r),e
        else:
            raise AssertionError('bound exceeded')

    def fire(self,t):
        if t>=self.start:
            t = self.start+(t-self.start)%self.p
        return self.seq[t]

    def regular(self,n):
        block = self.seq[self.start:]
        if sum(map(len,block))!=n or len(set().union(*block))!=n:
            return None
        return tuple(next(t for t in range(self.start,self.start+self.p)
                          if j in self.seq[t])%self.p for j in range(n))

    def check(self,row,n):
        assert (self.start,self.p)==(int(row['transient']),int(row['period']))
        phi = self.regular(n)
        assert row['phase']==(word(phi) if phi else '-')
        return phi


def transmit(adj, pulses, origin):
    """Forward paths that remain uncontested since the first frame tick."""
    paths = {}
    if origin not in pulses[0]:
        return paths
    active = {origin:(origin,)}
    for u,v in zip(pulses,pulses[1:]):
        grown = {}
        for j in v:
            parents = u & adj[j]
            if len(parents)==1:
                k = next(iter(parents))
                if k in active and j not in active[k]:
                    grown[j] = active[k]+(j,)
        paths.update(grown)
        active = grown
    return paths


def carriers(adj,phi,p):
    pulses = [frozenset(i for i,x in enumerate(phi) if x==t) for t in range(p)]
    table = {}
    for s,when in enumerate(phi):
        paths = transmit(adj,pulses[when:]+pulses[:when],s)
        table.update({(s,t):path for t,path in paths.items() if t not in adj[s]})
    return table


def screen(graphs,rows,starts,events,routes):
    all_starts = iter(starts)
    all_events = iter(events)
    found = []
    for g,(adj,row) in enumerate(zip(graphs,rows)):
        n = len(adj)
        positions = list(permutations(range(n),2))
        count = Counter()
        for a,b in positions:
            if b not in adj[a]:
                continue
            key = word((a,b))
            count['seeds'] += 1
            count['slots'] += sum(n-2 for s,t in positions if t not in adj[s])
            start = next(all_starts)
            assert (start['id'],start['seed'])==(str(g),key)
            init = Orbit(adj,{b},{a})
            phases = init.check(start,n)
            p = init.p
            if phases is None or p<4:
                continue
            count['pre_regular'] += 1
            pre = carriers(adj,phases,p)
            jobs = defaultdict(list)
            for k,path in pre.items():
                for v in path[1:-1]:
                    jobs[v].append(k)
            for v in sorted(jobs):
                event = next(all_events)
                assert (event['id'],event['seed'],event['v'])==(str(g),key,str(v))
                count['events'] += 1
                aligned = [init.fire(init.start+((phases[v]-init.start+t)%p)) for t in range(p)]
                assert v in aligned[0] and aligned[0]==wake(adj,aligned[-1],aligned[-2])
                e0 = aligned[0]-{v}
                wiped = Orbit(adj,e0,set())
                assert (wiped.start,wiped.p)==(int(event['erased_start']),int(event['erased_period']))
                assert not wiped.fire(wiped.start) and wiped.p==1
                count['erased_dead'] += 1
                old = tuple((c-phases[v])%p for c in phases)
                after = Orbit(adj,e0,aligned[-1])
                new = after.check(event,n)
                post = carriers(adj,new,p) if new and after.p==p else {}
                local = Counter()
                for s,t in sorted(jobs[v]):
                    local['eligible'] += 1
                    if new is None or after.p!=p or new[s]!=old[s]:
                        continue
                    local['clock'] += 1
                    if (s,t) not in post:
                        continue
                    local['delivered'] += 1
                    x,y = pre[s,t],post[s,t]
                    if len(set(x+y))!=len(x)+len(y)-2:
                        continue
                    local['rerouted'] += 1
                    dormant = any(not any((i in aligned[h] and j in aligned[h-1]) or
                                           (j in aligned[h] and i in aligned[h-1])
                                           for h in range(p)) for i,j in zip(y,y[1:]))
                    unchanged = len(x)==len(y)
                    separate = a!=v!=b
                    local['quiet'] += dormant
                    local['exact_quiet'] += unchanged and dormant
                    local['exact_all'] += unchanged
                    local['away'] += separate
                    local['away_quiet'] += separate and dormant
                    local['away_exact_quiet'] += separate and unchanged and dormant
                    found.append(tuple(map(str,(g,key,v,s,t,p,word(x),word(y),word(old),word(new),
                                                int(dormant),int(unchanged),int(separate)))))
                for field in ('eligible','clock','delivered','rerouted','quiet','exact_quiet'):
                    assert local[field]==int(event[field])
                count.update(local)
        for field in list(row)[4:]:
            assert count[field]==int(row[field]),(field,g,count[field],row[field])
    assert next(all_starts,None) is None and next(all_events,None) is None
    assert found==[tuple(row.values()) for row in routes]


def loops(adj,phi,p,exclude=None,both=None):
    # Nonempty reachability of a vertex from itself.
    paths = [{v for v in group if (phi[v]-phi[u])%p==1 and exclude not in (u,v)
              and (both is None or (both[v]-both[u])%p==1)} for u,group in enumerate(adj)]
    for k,row in enumerate(paths):
        for r in paths:
            if k in r:
                r.update(row)
    return any(i in reached for i,reached in enumerate(paths))


def measure(orbit,adj,past,p,s,t,wanted):
    j = len(past)
    # Stop on the first repeated frame-start state of the cycle, not an arbitrary horizon.
    scores = []
    offsets = set()
    start = -j
    while True:
        if start>=orbit.start:
            offset = start%orbit.p
            if offset in offsets:
                break
            offsets.add(offset)
        block = [past[h+j] if h<0 else orbit.fire(h) for h in range(start,start+p)]
        value = 0
        if s in block[0] and sum(s in x for x in block)==1 and sum(t in x for x in block)==1:
            tracked = transmit(adj,block,s)
            value = 1 if t not in tracked else 2+int(wanted==tracked[t])
        scores.append(value)
        start += p
    fail = lambda threshold: next((i for i,x in enumerate(scores) if x<threshold),-1)
    return (orbit.start,orbit.p,len(scores),scores[0],min(scores),fail(2),fail(1))


def pairs(graphs,routes,service,trials):
    experiments = iter(trials)
    assert len(routes)==len(service)
    for i,(route,stats) in enumerate(zip(routes,service)):
        adj = graphs[int(route['id'])]
        s,t,v,p = (int(route[k]) for k in ('S','T','v','P'))
        old,new,x,y = (decode(route[k]) for k in ('old_phase','new_phase','old','new'))
        j = x.index(v)
        at = lambda h: frozenset(k for k,a in enumerate(old) if a==h%p)
        past = [at(h) for h in range(-j,0)]
        r,e = at(-2),at(-1)
        cut = {(a,b) for a,b in zip(y,y[1:]) if old[a]==old[b]}
        assert bool(cut)==(route['quiet']=='1')
        all_through = not loops(adj,old,p,exclude=v)
        changed = not loops(adj,old,p,both=new)
        tests = [('miss',adj,r),('off',padded(adj,removed=v),r),('cut',padded(adj,cut=cut),r),
                 ('clear',adj,set())]
        for m in sorted(r):
            tests.extend([('drop'+SYMBOL[m],adj,r-{m}),('keep'+SYMBOL[m],adj,{m})])
        grades = {}
        for mode,links,keep in tests:
            z = Orbit(links,wake(links,e,keep)-{v},e)
            vals = measure(z,links,past,p,s,t,y)
            trial = next(experiments)
            assert (str(i),mode,*map(str,vals))==tuple(trial.values()),(i,mode,vals,trial)
            grades[mode] = vals[4]
        local = ''.join(SYMBOL[m] for m in sorted(r)
                        if grades['drop'+SYMBOL[m]]==0 and grades['keep'+SYMBOL[m]]==3)
        ok = bool(cut) and route['away']=='1' and all_through and changed and grades['miss']==3
        strong = ok and bool(local) and max(grades['off'],grades['cut'])<2
        assert tuple(stats.values())==tuple(map(str,(i,int(all_through),int(changed),len(r),
              int(ok),local or '-',int(strong),*(grades[k] for k in ('miss','off','cut','clear')))))


    assert next(experiments,None) is None


def confirm(data):
    rows,starts,events,routes,service,trials = [read(data(k+'.csv')) for k in
                                             ('graphs','starts','events','routes','service','trials')]
    graphs = topology.confirm(rows)
    screen(graphs,rows,starts,events,routes)
    print('Independent topology, starts, events and forward histories passed.')
    pairs(graphs,routes,service,trials)
    print('All window records and counterfactuals passed.')


if __name__=='__main__':
    from pathlib import Path
    confirm(lambda name:Path(name).read_text())
