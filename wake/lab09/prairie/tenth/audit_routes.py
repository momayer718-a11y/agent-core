"""Independent response refinement by output words, not the state-pair graph."""
from collections import Counter
from itertools import product
from pathlib import Path
import csv


def read(name):
    with Path(__file__).with_name(name).open() as f:
        return list(csv.reader(f))[1:]


def wire(n,code):
    start = code[:2]
    nodes = set('AB')
    adj = dict(zip('AB',[code[2:4],code[4:6]]))
    reachable = set(start)
    for _ in range(2):
        reachable.update(p for u in list(reachable & nodes) for p in adj[u])
    if not nodes<=reachable:
        return 'unused'
    safe = set(str(j) for j in range(1,n+1))
    for _ in range(2):
        safe.update(u for u,v in adj.items() if safe.intersection(v))
    if not nodes<=safe:
        return 'trapped'
    return start,adj


def event(start,adj,mask,door):
    v = start[door]
    while v in adj:
        k = 'AB'.index(v)
        v = adj[v][(mask//(2**k))%2]
        mask ^= 2**k
    return int(v),mask


def transitions(start,adj):
    rows = [[event(start,adj,s,d) for d in range(2)] for s in range(1<<len(adj))]
    for u,v in rows:
        p,x = u
        q,y = v
        c,s = rows[x][1]
        e,t = rows[y][0]
        assert (s,sorted((p,c)))==(t,sorted((q,e)))
    return rows


def one_network(tag,pins):
    if tag=='fixed':
        return tuple(map(str,pins)),{}
    adj = {'A':list(map(str,pins[:2]))}
    if tag=='shared':
        return ('A','A'),adj
    start = [str(pins[2])]*2
    start[int(tag[-1])] = 'A'
    return start,adj


def readout(n,table):
    # States just AFTER a bead comes out: gate number, control bits and vote count.
    # Starting groups are refined by each later gate number until stable.
    bank = []
    starts = []
    for short in range(2):
        mod = n+1-short
        block = len(table)*mod
        off = len(bank)
        for y in range(2):
            for state,row in enumerate(table):
                j,b = row[y]
                dest = j-int(short and j>n//2+1)
                for a in range(mod):
                    z,c = divmod(a+dest,mod)
                    bank.append((y,off+z*block+b*mod+c))
                    if int(a<n//2)==y:
                        starts.append((len(bank)-1,short,state))
    colors = [y for y,_ in bank]
    answer = [None,None]
    for t in range(1,len(bank)+1):
        ways = [[0]*(len(bank)+1) for _ in range(4)]
        for v,d,s in starts:
            ways[2+d][colors[v]] += 1
            if not s:
                ways[d][colors[v]] += 1
        matched = []
        for j in (0,1):
            a,b = ways[2*j:2*j+2]
            count = sum(i*k for i,k in zip(a,b) if i)
            if not count and answer[j] is None:
                answer[j] = t
            matched.append(count)
        if not matched[1]:
            break
        mapping = {}
        refined = []
        for y,dest in bank:
            key = (y,colors[dest])
            refined.append(mapping.setdefault(key,len(mapping)))
        if colors==refined:
            break
        colors = refined
    else:
        raise AssertionError('refinement failed to stabilize')
    return [str(x or 'inf') for x in answer]+list(map(str,matched))


def audit_one():
    rows = read('one.csv')
    all_keys = set()
    for sn,kind,pins,*expected in rows:
        n = int(sn)
        pp = list(map(int,pins.split()))
        assert all(j in range(1,n+1) and j!=n//2+1 for j in pp)
        assert len(pp)==(2 if kind in ('shared','fixed') else 3)
        all_keys.add((n,kind,pins))
        g = transitions(*one_network(kind,pp))
        assert readout(n,g)==expected,(sn,kind,pins)
    assert len(all_keys)==len(rows)==sum(2*((n-1)**2+(n-1)**3) for n in range(3,18,2))
    print('Response partitions, zero or one switch:',len(rows))


def audit_two():
    rows = read('two.csv')
    expected = {(int(n),code):r for n,code,*r in rows}
    assert len(expected)==len(rows)
    for report in read('two_counts.csv'):
        n = int(report[0])
        labels = 'AB'+''.join(str(j) for j in range(1,n+1) if j!=n//2+1)
        count = Counter()
        for pins in product(labels,repeat=6):
            key = ''.join(pins)
            g = wire(n,key)
            if isinstance(g,str):
                count[g] += 1
                continue
            count['legal'] += 1
            assert ['1',*readout(n,transitions(*g))]==expected.pop((n,key)),(n,key)
        assert [count['unused'],count['trapped'],count['legal']]==list(map(int,report[2:5]))
    assert not expected
    print('Response partitions, two switches:',len(rows))


if __name__=='__main__':
    audit_one()
    audit_two()
