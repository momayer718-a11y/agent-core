"""Independent replay of headline counts. Standard library only, no host import."""
from collections import Counter
from contextlib import closing
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path
import random
import sqlite3
import sys


def check(condition):
    if not condition:
        raise ValueError('record mismatch')


def records(folder):
    uri=(folder/'private/live.sqlite').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory=sqlite3.Row
        check(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
        rows=[]
        for row in db.execute('SELECT * FROM decisions ORDER BY rowid'):
            x=dict(row)
            for k in ['args','input','result']:
                x[k]=json.loads(row[k])
            v=x['result']
            check(list(map(int,x['args']))==v)
            check(set(v)<=set(range(1,17)) and len(set(v))==len(v)==(16 if 'ash' in x['input'] else 8))
            rows.append(x)
    return rows


def ids(i,g):
    return random.Random(f'mosaic-v1|{i}|{g}|addresses').sample(range(16),16)


def normalized(s):
    return frozenset(range(16))-s if 0 in s else frozenset(s)


def decode(v,order):
    return frozenset(order[x-1] for x in v)


def equal(a,b):
    return normalized(a)==normalized(b)


def verify_ring(rows):
    cases={(v['island'],v['gen'],v['arm']):v for v in rows}
    counts=Counter()
    for i in range(12):
        for a in 'XYTNB':
            first,second,third=[cases[i,g,a] for g in range(3)]
            fire=decode(first['result'],ids(i,0))
            ring=[ids(i,1)[j-1] for j in second['result']]
            final=decode(third['result'],ids(i,2))
            check(fire==decode(second['input']['ash'],ids(i,1)))
            links=third['input']['links']
            for j,p in enumerate(ring):
                check(decode(links[ids(i,2).index(p)],ids(i,2))=={ring[j-1],ring[(j+1)%16]})
            n=sum((p in fire)!=(ring[j-1] in fire) for j,p in enumerate(ring))
            group=n if n in [2,16] else 'other'
            counts[group,'n']+=1
            counts[group,'complete']+=int(equal(fire,final))
            if a in 'XY':
                prefix=first['input']
                surface=prefix['surface']
                k=0 if a=='X' else 1
                mapping={r[k]:r[2] for r in surface if r[2]!='·'}
                selected={ids(i,0)[j] for j,r in enumerate(surface) if mapping[r[k]]==prefix['want']}
                counts[a,'fire']+=int(selected==fire)
                counts[a,'old left']+=int(equal(selected,final))
                counts['unmarked']+=8-len((selected^fire)&set(range(8,16)))
            if (i,a)==(1,'X'):
                check(fire==set(range(8,16)) and final==set(range(8)) and n==16)
    print('raw rings',dict(counts))


def verify_tides(rows,masked,renumber):
    before={(r['island'],r['arm']):decode(r['result'],ids(r['island'],3))
            for r in rows if r['gen']==3}
    fifth={(r['island'],r['arm']):r for r in rows if r['gen']==4}
    totals=Counter()
    for row in masked:
        i,a=row['island'],row['arm']
        prev=fifth[i,a]
        tab=prev['input']['table']
        gaps={ids(i,4)[j] for j,x in enumerate(tab) if x[-1]=='·'}
        check(row['input']['table']==[[x[-1]] for x in tab])
        if a!='r':
            check(gaps==before[i,a])
        for mode,record in [('sand',prev),('fog',row)]:
            group=decode(record['result'],ids(i,4))
            totals[mode,'fake' if a=='r' else 'real']+=int(equal(group,gaps))
            totals[mode,'fit']+=max(len(group^gaps),16-len(group^gaps))
            totals[mode,'colour']+=int(equal(group,{ids(i,4)[j] for j,x in enumerate(tab) if x[0]=='白'}))
    print('raw fifth',dict(totals))
    print('complement',before[5,'u'].isdisjoint(before[5,'y']))
    check(before[5,'u'].isdisjoint(before[5,'y']))
    scores=Counter()
    for v in renumber:
        seen={j for j,x in enumerate(v['input']['table']) if x[0]!='·'}
        check(len(seen)==8 and len(seen&set(range(8)))==4 and len(seen&set(range(0,16,2)))==4)
        decoded=decode(v['result'],range(16))
        scores[v['arm'],'complete']+=int(equal(decoded,seen))
        scores[v['arm'],'cross']+=int(v['model']!='5.6-luna' and equal(decoded,seen))
    print('renumber raw',dict(scores))


def verify_holdout(rows):
    # Work in the reader's own coordinate system. A hole is directly visible.
    # No private truth, pulse directions, seed implementation or mark arrays needed.
    rows={(v['island'],v['phase'],v['arm']):v for v in rows}
    groups=('X','Y','M')
    check(len(rows)==144)
    for phase in ('f','s'):
        points=0
        dist=[1]
        exact=0
        upper=0
        for i in range(16):
            holes=[]
            outs=[]
            for arm in groups:
                view=rows[i,phase,arm]
                table=view['input']['table']
                holes.append({j for j,v in enumerate(table,1) if v[-1]=='·'})
                outs.append(set(view['result']))
                check([row[-1] for row in rows[i,'f',arm]['input']['table']]==
                      [row[-1] for row in rows[i,'s',arm]['input']['table']])
            upper+=len({frozenset(h) for h in holes})
            credits=[]
            for j,selected in enumerate(outs):
                distance=[abs(4-len(selected&h)) for h in holes]
                credit=[0 if x<max(distance) else 6//distance.count(x) for x in distance]
                exact+=int(distance[j]==4)
                points+=credit[j]
                credits.append(credit)
            possible=[sum(credits[j][index] for j,index in enumerate(perm)) for perm in permutations(range(3))]
            expanded=[0]*(len(dist)+18)
            for previous,freq in enumerate(dist):
                for k in possible:
                    expanded[previous+k]+=freq
            dist=expanded
        check(sum(dist)==6**16)
        print('raw holdout',phase,'maximum with full holes',upper,'read exactly',exact,
              'credits',Fraction(points,6),'out of 48','upper tail',sum(dist[points:])/sum(dist))


def verify_twins(rows):
    # Independent calculation from the actual surface cells. Derive twins
    # and consensus from what was written, without importing terrain rules.
    lookup = {(r['island'], r['phase'], r['arm']): r for r in rows}
    flow = {g: Counter() for g in 'fs'}
    deltas = []
    for i in range(16):
        original = lookup[i, 'p', 'M']['input']['surface']
        # Map the public IDs of the two generations onto the same sites.
        names = {g: random.Random(f'mosaic-v1|drift|{i}|{g}|addresses').sample(range(16), 16)
                 for g in 'pr'}
        cells = {}
        written = {}
        for pos, (rock, grain, value) in zip(names['p'], original, strict=True):
            if value != '·':
                cells.setdefault((rock, grain), []).append(pos)
                written[pos] = value
        check(len(cells) == 4 and all(len(pair) == 2 for pair in cells.values()))
        pairs = [(x, y) for x, y in cells.values() if written[x] != written[y]]
        check(len(pairs) == 2)
        anchors = set(written) - {j for pair in pairs for j in pair}
        def interpretation(g):
            selected = decode(lookup[i, g, 'M']['result'], names['p' if g == 'p' else 'r'])
            up = sum((j in selected) == (written[j] == '阳') for j in anchors)
            for x, y in pairs:
                if (x in selected) == (y in selected):
                    yield 'together'
                elif up == 2:
                    yield 'undirected'
                elif ((x in selected) == (written[x] == '阳')) == (up > 2):
                    yield 'as marked'
                else:
                    yield 'reversed'
        before = list(interpretation('p'))
        change = 0
        for g in 'fs':
            transitions = list(zip(before, interpretation(g), strict=True))
            flow[g].update(transitions)
            change += transitions.count(('as marked', 'as marked')) * (1 if g == 'f' else -1)
        deltas.append(change)
    for g in 'fs':
        print('raw twin transitions', g, dict(flow[g]))
    # Enumerate signs directly rather than using the main convolution routine.
    from itertools import product
    tail = sum(abs(sum(s*v for s, v in zip(signs, deltas))) >= abs(sum(deltas))
               for signs in product([-1, 1], repeat=len(deltas)))
    print('raw continuous contrast', deltas, 'two-sided', tail / (2 ** len(deltas)))
    return flow


def review(root):
    runs={key:records(root/key) for key in ('','cut','repeat','tide','fog','rename','drift')}
    check([len(x) for x in runs.values()]==[180,24,36,84,48,24,144])
    check(len({x['lane'] for group in runs.values() for x in group})==540)
    print('independent audit',sum(map(len,runs.values())),'rows')
    verify_ring(runs[''])
    verify_tides(runs['tide'],runs['fog'],runs['rename'])
    verify_holdout(runs['drift'])
    verify_twins(runs['drift'])


if __name__=='__main__':
    review(Path(sys.argv[1]).resolve())
