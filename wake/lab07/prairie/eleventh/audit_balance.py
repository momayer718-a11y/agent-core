"""Independent bounded graph reconstruction and checks on every saved cycle."""
from itertools import permutations
from functools import cache
from audit import (WATER, compact, draw, expand, index, payment, result, same,
                   sequence, wet)
from audit_cargo import class_of, GRID


def rot(v,j):
    return v.at if j==len(v.all)-1 else j+1


@cache
def options(rate):
    return frozenset(permutations(rate))


def counts(row,st,p):
    same(row,'start wet uses gaps length result',st,p.count,p.times,p.bad,p.size,class_of(p))


def closure(g,permit):
    # Reachability along at least one edge by successively allowing
    # each vertex as an intermediate. This uses no SCC algorithm.
    f = {s:set(g[s])&permit for s in permit}
    for k in permit:
        for v in permit:
            if k in f[v]:
                f[v].update(f[k])
    cyc = {s for s in permit if s in f[s]}
    return cyc,cyc|{s for s in permit if f[s]&cyc}


def matched(b,t,v,ink,level):
    # Construct each constraint level afresh and do not share a graph.
    pending = {(0,v.all[0])}
    g = {}
    while pending:
        s = pending.pop()
        if s in g:
            continue
        j,h = s
        k = rot(v,j)
        donor = v.all[j]
        charge = ink[wet(donor)]
        ref = v.all[k]
        rnet = sum(ref)-sum(b.tomorrow(donor,v.word[j]))
        z = b.pick(h,t)
        g[s] = {}
        for p in options(charge):
            if any(x and not y for x,y in zip(p,h)):
                continue
            y = b.tomorrow(h,z,p)
            if sum(y)!=sum(ref):
                continue
            if level>1 and sum(y)-sum(b.tomorrow(h,z))!=rnet:
                continue
            if level>2 and wet(y)!=wet(ref):
                continue
            g[s].setdefault((k,y),set()).add(p)
        pending.update(set(g[s])-g.keys())
    return g


class Study:
    def __init__(self,full):
        self.full = full
        self.reach = index('reach',GRID+' level')
        self.proofs = index('proofs',GRID+' level kind')
        self.prefix = index('prefix',GRID+' j')
        self.ports = index('ports',GRID)
        self.switch = index('changes',GRID+' kind j replaced')
        self.size = index('sizes',GRID+' kind j')
        self.fixed = index('fixed',GRID+' order') if full else {}
        self.done = 0
        self.fail = [0]*3

    def graph(self,key,b,t,m,v,ink,level):
        row = self.reach.pop((*key,str(level)))
        g = matched(b,t,v,ink,level)
        cyclic,live = closure(g,set(g))
        off = {(k,h) for k,h in g if h!=v.all[k]}
        broken = {s for s in cyclic if not draw(s[1])}
        dry = {s for s in cyclic if not all(s[1][i] for i in b.path[m])}
        unused,_ = closure(g,{s for s in g if b.pick(s[1],t)!=m})
        fail = int(bool(broken|dry|unused))
        self.fail[level-1] += fail
        same(row,'status vertices edges live cycle off viable recurrent gaps dry unused fail',
             'ok',len(g),sum(len(a) for a in g.values()),len(live),len(cyclic),len(off),
             len(off&live),len(off&cyclic),len(broken),len(dry),len(unused),fail)
        for kind,group in [('gaps',broken),('dry',dry),('unused',unused),('other',off&cyclic)]:
            if not group:
                continue
            witness = self.proofs.pop((*key,str(level),kind))
            xs = tuple(map(expand,witness['inventory'].split(',')))
            inks = tuple(map(expand,witness['coating'].split(',')))
            q = int(witness['start'])
            assert xs[0]==v.all[0] and len(xs)==len(inks) and 0<=q<len(xs)
            phases,j = [],0
            for h in xs:
                phases.append((j,h))
                if kind=='gaps':
                    assert b.pick(h,t)==v.word[j]
                j = rot(v,j)
            assert phases[q] in group and phases[q][0]==j
            for x,y,p in zip(phases,phases[1:]+[phases[q]],inks):
                assert p in g[x][y]
            if kind=='unused':
                assert all(b.pick(h,t)!=m for k,h in phases[q:])

    def alts(self,key,b,t,m,v,ink,kind,j):
        h = v.all[j]
        y = payment(v,j+1)
        all_ways = options(ink[wet(h)])-{ink[wet(h)]}
        wet_only = [p for p in all_ways if all(h[k] or not p[k] for k in range(5))]
        after = {p:b.tomorrow(h,b.pick(h,t),p) for p in wet_only}
        moved = {p:x for p,x in after.items() if x!=y}
        eq = {p:x for p,x in moved.items() if sum(x)==sum(y)}
        aligned = {p:x for p,x in eq.items() if wet(x)==wet(y)}
        suffix = (*key,kind,str(j))
        same(self.size.pop(suffix),'options onWet different sameTotal sameWet unique',
             len(all_ways),len(wet_only),len(moved),len(eq),len(aligned),len(set(aligned.values())))
        for altered in set(aligned.values()):
            r = self.switch.pop((*suffix,compact(altered)))
            ways = sorted(compact(a) for a,x in aligned.items() if x==altered)
            same(r,'h paint real ways move prices',compact(h),compact(ink[wet(h)]),compact(y),','.join(ways),
                 int(b.pick(y,t)==b.pick(altered,t)),int(b.bids(y,t)==b.bids(altered,t)))
            future = b.simulate(altered,ink,t)
            counts(r,future.at,result(future,m,b.path[m]))


    def fixed_maps(self,key,b,t,m,v,ink):
        for perm in permutations(range(5)):
            row = self.fixed.pop((*key,compact(perm)))
            phase,x = 0,v.all[0]
            order = {}
            checks = []
            moves = []
            while (phase,x) not in order:
                order[phase,x] = len(order)
                base = v.all[phase]
                a = b.pick(x,t)
                moves.append(a)
                rate = ink[wet(base)]
                p = tuple(rate[i] for i in perm)
                y = b.tomorrow(x,a,p)
                expected = v.all[rot(v,phase)]
                nd = sum(y)-sum(b.tomorrow(x,a))
                od = sum(expected)-sum(b.tomorrow(base,v.word[phase]))
                checks.append((rate==p,all(i or not j for i,j in zip(x,p)),nd==od,sum(x)==sum(base),
                               wet(x)==wet(base),a==v.word[phase],x==base))
                x,phase = y,rot(v,phase)
            w = sequence([h for j,h in order],moves,order[phase,x])
            p = result(w,m,b.path[m])
            same(row,'count start same onWet net total wet move state result',len(order),w.at,
                 *(int(all(flags)) for flags in zip(*checks)),class_of(p))

    def pair(self,key,b,t,m,u,v,ink):
        self.done += 1
        suppressed = b.simulate(v.all[0],ink,t,exclude=m)
        assert not any(map(draw,suppressed.all))
        assert b.simulate(v.all[0],{k:(0,)*5 for k in ink},t)==u
        same(self.ports.pop(key),'count start flowing discharged banned banStart',
             len(u.all),u.at,sum(map(draw,u.all)),sum(WATER[wet(x)] for x in u.all),
             len(suppressed.all),suppressed.at)
        for j,x in enumerate(v.all):
            rest = b.simulate(x,d=t)
            row = self.prefix.pop((*key,str(j)))
            same(row,'h once cycle',compact(x),int(x==payment(v,2)),int(j>=v.at))
            counts(row,rest.at,result(rest,m,b.path[m]))
        self.alts(key,b,t,m,v,ink,'first',1)
        for j in range(v.at,len(v.all)):
            self.alts(key,b,t,m,v,ink,'phase',j)
        for level in (1,2,3):
            self.graph(key,b,t,m,v,ink,level)
        if self.full:
            self.fixed_maps(key,b,t,m,v,ink)

    def finish(self):
        assert not any([self.reach,self.proofs,self.ports,self.prefix,self.size,self.switch,self.fixed])
        assert self.done==236 and self.fail==[16,16,0]
        print('Independent transitive closure and every witness checked, 708 graphs, failures',
              self.fail,flush=True)
