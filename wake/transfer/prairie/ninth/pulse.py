"""A finite-state census, using masks for E and R and integer firing phases."""
from collections import Counter
from functools import cache
from shapes import catalog

DIGITS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
LIMIT = 128


def code(seq):
    return ''.join(DIGITS[i] for i in seq)


def csv_text(rows):
    return ''.join(','.join(map(str,row))+'\n' for row in rows)


def model(n, edges):
    neighbors = [0]*n
    for i,j in edges:
        neighbors[i] |= 1<<j
        neighbors[j] |= 1<<i

    @cache
    def spread(e):
        if not e:
            return 0
        h = e & -e
        return neighbors[h.bit_length()-1] | spread(e-h)

    def update(z):
        e,r = z
        return spread(e) & ~(e|r), e

    @cache
    def run(z):
        when, states = {}, []
        for t in range(LIMIT+1):
            if z in when:
                u = when[z]
                period = t-u
                ticks = [[i % period for i in range(u,t) if states[i][0] & (1<<j)]
                         for j in range(n)]
                phi = None
                if all(len(row)==1 for row in ticks):
                    phi = tuple(row[0] for row in ticks)
                return u,period,phi
            when[z] = t
            states.append(z)
            z = update(z)
        return -1,0,None

    def snapshot(phi,p,t):
        return tuple(sum(1<<j for j,x in enumerate(phi) if x == (t-lag)%p)
                     for lag in (0,1))

    @cache
    def routes(p, phi):
        owner = {}
        for j in range(n):
            ins = neighbors[j] & snapshot(phi,p,phi[j]-1)[0]
            if ins.bit_count() == 1:
                owner[j] = ins.bit_length()-1
        paths = {}
        for target in range(n):
            path = (target,)
            while len(path)<p and path[0] in owner:
                s = owner[path[0]]
                if s in path:
                    break
                path = (s,)+path
                if len(path)>=3 and not neighbors[target] & (1<<s):
                    paths[s,target] = path
        return paths

    return update, run, snapshot, routes


GHEADER = 'id,n,shape,edges,seeds,slots,pre_cut,pre_regular,events,erased_dead,erase_cut,post_cut,eligible,clock,delivered,rerouted,quiet,exact_quiet,exact_all,away,away_quiet,away_exact_quiet'.split(',')
SHEADER = 'id,seed,transient,period,phase'.split(',')
EHEADER = 'id,seed,v,erased_start,erased_period,transient,period,phase,eligible,clock,delivered,rerouted,quiet,exact_quiet'.split(',')
RHEADER = 'id,seed,v,S,T,P,old,new,old_phase,new_phase,quiet,exact,away'.split(',')


def census():
    graphs, starts, events, successes = [GHEADER], [SHEADER], [EHEADER], [RHEADER]
    for idx,(n,key,edges) in enumerate(catalog()):
        update,run,snapshot,routes = model(n,edges)
        c = Counter()
        oriented = sorted((*edges,*((b,a) for a,b in edges)))
        c['seeds'] = len(oriented)
        c['slots'] = len(oriented)*(n*(n-1)-2*len(edges))*(n-2)
        for tail,head in oriented:
            seed = code((tail,head))
            u,p,phi = run((1<<head,1<<tail))
            starts.append((idx,seed,u,p,code(phi) if phi else '-'))
            if not p:
                c['pre_cut'] += 1
            if not phi or p<4:
                continue
            c['pre_regular'] += 1
            base = routes(p,phi)
            for v in range(n):
                jobs = sorted(k for k,path in base.items() if v in path[1:-1])
                if not jobs:
                    continue
                c['events'] += 1
                old = tuple((x-phi[v])%p for x in phi)
                normal = update(snapshot(old,p,-1))
                assert normal == snapshot(old,p,0)
                assert run(normal) == (0,p,old) and routes(p,old)==base
                z = normal[0] ^ (1<<v), normal[1]
                eu,ep,ex = run((z[0],0))
                c['erase_cut'] += ep == 0
                c['erased_dead'] += ep == 1 and ex is None
                a,q,new = run(z)
                c['post_cut'] += q == 0
                later = routes(q,new) if q == p and new else {}
                f = Counter()
                for s,t in jobs:
                    f['eligible'] += 1
                    if p!=q or new is None or old[s]!=new[s]:
                        continue
                    f['clock'] += 1
                    if (s,t) not in later:
                        continue
                    f['delivered'] += 1
                    x,y = base[s,t], later[s,t]
                    if set(x[1:-1]) & set(y[1:-1]):
                        continue
                    f['rerouted'] += 1
                    quiet = any((old[i]-old[j])%p not in (1,p-1) for i,j in zip(y,y[1:]))
                    exact = len(x)==len(y)
                    away = v not in (tail,head)
                    f['quiet'] += quiet
                    f['exact_quiet'] += quiet and exact
                    f['exact_all'] += exact
                    f['away'] += away
                    f['away_quiet'] += away and quiet
                    f['away_exact_quiet'] += away and quiet and exact
                    successes.append((idx,seed,v,s,t,p,code(x),code(y),code(old),
                                      code(new),int(quiet),int(exact),int(away)))
                c.update(f)
                events.append((idx,seed,v,eu,ep,a,q,code(new) if new else '-',
                               *(f[k] for k in EHEADER[8:])))
        graphs.append((idx,n,key,len(edges),*(c[k] for k in GHEADER[4:])))
    return graphs,starts,events,successes


if __name__ == '__main__':
    from pathlib import Path
    tables = census()
    for name,table in zip(('graphs','starts','events','routes'),tables):
        data = csv_text(table)
        print(name,len(table)-1,len(data))
        if len(data)<3900000:
            Path(name+'.csv').write_text(data)
    print(dict(zip(GHEADER[4:],map(sum,list(zip(*tables[0][1:]))[4:]))))
