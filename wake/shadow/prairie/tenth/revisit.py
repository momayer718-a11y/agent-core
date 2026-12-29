"""Replay the retained graphs, changing the observation and entry conditions."""
from collections import Counter
from csv import DictReader


def walk(n,tap,links,s,x,cached):
    seen = {}
    u = x
    reads = ''
    first = -1
    while u!=n+1:
        key = u,s,first
        if key in seen:
            return None,reads,len(seen)-seen[key]
        seen[key] = len(seen)
        if u==n:
            if first<0 or not cached:
                bit = (s>>tap)&1
                if cached:
                    first = bit
            else:
                bit = first
            reads += str(bit)
        else:
            bit = (s>>u)&1
            s ^= 1<<u
        u = links[2*u+bit]
    return s,reads,0


def reach(f):
    seen = {0}
    seq = [0]
    hangs = False
    for s in seq:
        for op in f:
            if op[s] is None:
                hangs = True
            elif op[s] not in seen:
                seq.append(op[s])
                seen.add(op[s])
    return seen,hangs


def remembers(f,states):
    a,b = f
    return {a[s] for s in states}.isdisjoint({b[s] for s in states})


def warm(f):
    layer = set(range(len(f[0])))
    for b in range(len(layer)+1):
        if remembers(f,layer):
            return b
        after = {op[s] for s in layer for op in f}
        if after==layer:
            return -1
        layer = after
    raise ValueError('image chain did not stabilize')


def compare(n,tap,links):
    states = range(1<<n)
    fresh = [[walk(n,tap,links,s,x,False) for s in states] for x in (0,1)]
    f = [[end for end,_,_ in col] for col in fresh]
    reachable,hangs = reach(f)
    if hangs or not remembers(f,reachable) or any(None in op for op in f):
        raise ValueError('invalid retained graph')
    observations = [col[s][1] for col in fresh for s in reachable]
    visits = max(map(len,observations))
    changed = any(len(set(r))>1 for r in observations)
    g = [[walk(n,tap,links,s,x,True)[0] for s in states] for x in (0,1)]
    live,fail = reach(g)
    status = 'hang' if any(None in op for op in g) else ('keep' if remembers(g,live) else 'lose')
    return warm(f),visits,int(changed),status,int(fail)


def experiment(retained):
    traces = ['n,tap,links,b,max_reads,changed,cached,hang_from_zero']
    totals = Counter()
    first = {}
    for row in DictReader(retained):
        n,tap,code = int(row['n']),int(row['tap']),row['links']
        results = compare(n,tap,tuple(map(int,code)))
        if int(row['max_reads'])!=results[1]:
            raise ValueError('visit mismatch')
        key = (n,*results)
        first.setdefault(key,(tap,code))
        totals[key] += 1
        traces.append(','.join(map(str,(n,tap,code,*results))))
    groups = ['n,b,max_reads,changed,cached,hang_from_zero,count,tap,links']
    for key in sorted(totals):
        groups.append(','.join(map(str,(*key,totals[key],*first[key]))))
    return {'revisit':traces,'effects':groups}


if __name__ == '__main__':
    from pathlib import Path
    for name,rows in experiment(Path('retention.csv').read_text().splitlines()).items():
        Path(name+'.csv').write_text('\n'.join(rows)+'\n')
