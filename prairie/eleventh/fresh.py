"""Reconstruct every qualifying episode and split only at the first wetting."""
from collections import Counter
import sys
from old import original
from world import (FIELDS, drop, event, helpers, outcome, read, reads, return_paths,
                   table, depends)

SCHEMA = ('seed draw life target phase dry wet side born absent alt remaining used ' + FIELDS)
MATCH = 'set pairs higher equal lower unresolved sources high_sources low_sources'
GROUP = 'set spells sources read saved lost both longer sooner equal unknown joint mutual first strict_boards offset'


def history(v):
    n, i, l, a, phase, owner, start, period, d, w, spells, need, new = v
    p, ring, step = original(n, i, l)
    assert p == start and len(ring) == period
    assert all(s[3][a] for s in ring) and depends(step, ring, a, a) == 1
    s = ring[phase]
    assert step(s)[1][owner] == a and step(s)[1][1-owner] != a
    x = event(s, step, a, d, w)
    ab = [all(not s[3][b] for s in ring) for b in range(6)]
    h = list(helpers(step, x, a, d, w))
    assert spells == sum(1<<b for b,j,t in h)
    assert need == sum(1<<b for b,j,t in h if t < 0)
    assert new == sum(1<<b for b,j,t in h if t < 0 and ab[b])
    return step, x, h, ab


def records(v):
    step, x, h, ab = history(v)
    n, i, l, a, phase, _, _, _, d, w, *_ = v
    paths = return_paths(step, x, a, l)
    for b, j, alt in h:
        used = int(any(reads(x[k],b) for k in range(j+1,w+1)))
        assert alt >= 0 or used
        fields = n,i,l,a,phase,d,w,b,j,int(ab[b]),alt,x[-1][3][b],used
        yield (*fields, *outcome(step, a, b, paths))


def score(r):
    return {'saved':1, 'lost':-1, '?':None}.get(r[-3],0)


def pairs(group):
    for a in group:
        if a[10] >= 0:
            continue
        for b in group:
            if b[10] < 0:
                continue
            yield a,b


def strict(r):
    return r[-3:] == ('saved',1,1) and r[-4] > 0


def table_of_pairs(paired):
    for key, f in [
            ('all',lambda x,y:True),
            ('near',lambda x,y:x[9]==y[9] and abs(x[11]-y[11])<=4),
            ('same',lambda x,y:x[9]==y[9] and x[11]==y[11])]:
        z = [(x[0],score(x),score(y)) for x,y in paired if f(x,y)]
        v = [None if b is None or c is None else (b>c)-(b<c) for a,b,c in z]
        yield (key,len(v),v.count(1),v.count(0),v.count(-1),v.count(None),
               len(set(x[0] for x in z)),
               len(set(x[0] for x,j in zip(z,v) if j==1)),
               len(set(x[0] for x,j in zip(z,v) if j==-1)))


def report(y, paired, write=False):
    rows = []
    for label in ['all', 'absent','present']:
        z = [r for r in y if label=='all' or (r[9]==1)==(label=='absent')]
        c = Counter(r[-3] for r in z)
        strong = sorted(r for r in z if strict(r))
        counter = sorted(r for r in z if r[-3]=='lost')
        off = [r for r in strong if (r[7]-r[3])%6!=3]
        rows.append((label,len(z),len({r[0] for r in z}),sum(r[13]>0 for r in z),
                     *(c[e] for e in 'saved lost both longer sooner tie ?'.split()),
                     sum(r[-3]=='saved' and r[15]==-1 for r in z),
                     sum(r[-3:]==('saved',1,1) for r in z), len(strong),
                     len({r[0] for r in strong}),len(off)))
        print(label, rows[-1], 'saved sources', len({r[0] for r in z if r[-3]=='saved'}),
              'lost sources', len({r[0] for r in counter}), 'strong', strong[:1],
              'off',off[:1], 'opposite effect',counter[:1])
        print('delta',Counter((r[7]-r[3])%6 for r in strong))
    table('effect.csv',GROUP,rows,write)
    pair_rows = list(table_of_pairs(paired))
    print('Peers',pair_rows)
    table('pair.csv',MATCH,pair_rows,write)


def run(write=False):
    y, paired = [], []
    total = Counter()
    for c in read('grid.csv'):
        total.update({k:int(x) for k,x in c.items()})
    j = 0
    for chunk in range(8):
        spells = []
        for row in read('part%d.csv'%chunk):
            z = list(records(tuple(map(int,row.values()))))
            paired.extend(pairs(z))
            y.extend(r for r in z if r[10]<0)
            spells.extend(z)
            j += 1
        print('Segment',chunk,len(spells),len(y),flush=True)
        table('fate%d.csv'%chunk,SCHEMA,spells,write)
    assert total['events']==j and total['helpers']==len(y) and total['fresh']==sum(r[9] for r in y)
    print('Censored outcomes',sum(-2 in r[15:] for r in y))
    report(y,paired,write)


if __name__=='__main__':
    run('--write' in sys.argv)
