"""Check schedules in the original colors and validate every local certificate."""
from collections import Counter
from csv import DictReader
from itertools import product
import json


def require(test, what):
    if not test:
        raise ValueError(what)


DIGITS = '0123'
PALETTE = [i+j for i in DIGITS for j in DIGITS if i <= j]
SYMBOLS = 'A+B-'


def selector(x, y, z):
    return PALETTE.index(''.join(sorted([str((x-y) % 4), str((z-y) % 4)])))


def update(rule, state, i):
    v = [int(state[j]) for j in (i-1, i, (i+1) % len(state))]
    new = str((v[1] + int(rule[selector(*v)])) % 4)
    return state[:i]+new+state[i+1:]


def same_offset(w, z):
    return len({(int(a)-int(b)) % 4 for a,b in zip(w,z,strict=True)}) == 1


def full_graph(n):
    # No quotient. Precompute all four possible local actions per station.
    matrix, goals = [], set()
    for num, w in enumerate(product(range(4), repeat=n)):
        row = []
        for j,y in enumerate(w):
            t = selector(w[j-1], y, w[(j+1) % n])
            row.append((t, tuple(num+(((y+d) % 4)-y)*4**(n-1-j) for d in range(4))))
        matrix.append(row)
        edges = [(v-u) % 4 for u,v in zip(w, w[1:]+w[:1])]
        if max(edges.count(1), edges.count(3)) == n-1:
            goals.add(num)
    require(len(goals)==8*n, 'sweep count')
    return matrix, goals


def fair(vertices, graph, n):
    """Greatest subset allowing a path to every desired next label inside it.

    Delete states from which an indicated label cannot be used within the
    present set. At a fixed point concatenate finite paths to 0,1,... repeatedly.
    """
    live = set(vertices)
    while True:
        before = len(live)
        for i in range(n):
            lost = {v for v in live if graph[v][i] not in live}
            while lost:
                reduced = {v for v in lost if all(u in lost or u not in live for u in graph[v])}
                if len(reduced) == len(lost):
                    break
                lost = reduced
            live.difference_update(lost)
        if len(live) == before:
            return live


def check_fair(rows, cohort):
    for n in (5,7):
        matrix, goals = full_graph(n)
        nonwaves = set(range(4**n))-goals
        for name in cohort:
            r = rows.pop(0)
            require((int(r['n']),r['rule'])==(n,name), 'fair row order')
            rule = tuple(map(int,name))
            graph = [tuple(dest[rule[t]] for t,dest in row) for row in matrix]
            for g in goals:
                changed = [i for i,v in enumerate(graph[g]) if v!=g]
                require(len(changed)==1 and graph[g][changed[0]] in goals, 'unstable wave')
            live = fair(nonwaves, graph, n)
            require(len(live)==int(r['can_avoid']) and (0 in live)==bool(int(r['zero_can_avoid'])),
                    'fair basin')
            w = '0'*n
            for label in r['from_zero']:
                w = update(name,w,int(label))
            require(same_offset(w,r['loop_start']), 'wrong startup prefix')
            require(set(r['repeat'])==set(map(str,range(n))), 'unfair walk')
            z = w
            for label in r['repeat']*4:
                require(int(z,4) in live, 'walk visits a forced sweep')
                z = update(name,z,int(label))
            require(z==w, 'no closure')
        print('All fair basins and schedules agree on',4**n,'unmerged states per table.',flush=True)
    require(not rows, 'extra fair rows')


def check_seams(data, cohort):
    rows = list(DictReader(data['seams'])) + list(DictReader(data['longer']))
    covered = {5:set(),7:set(),9:set()}
    observed = Counter()
    keys = set()
    for r in rows:
        n, e, name = int(r['n']), int(r['edge']), r['rule']
        keys.add((n,name,e))
        triple = str((-e) % 4)+'0'+str(e)
        temp = triple
        period = 0
        for i in range(1,5):
            temp = update(name,temp,1)
            if temp==triple:
                period = i
                break
        require(period==int(r['single_return']), 'single return')
        if int(r['fair_loop']):
            w = r['start']
            require(len(w)==n and w[:2]=='0'+str(e),'seam start')
            require(set(r['schedule'])==set(map(str, range(n))), 'missing site label')
            for label in r['schedule']:
                w = update(name,w,int(label))
                require(w[:2]==r['start'][:2], 'moved endpoints')
            require(w==r['start'], 'not closed')
            observed[n,'loop'] += 1
            if period:
                # Replay after physically inserting four extra sites.
                covered[n].add(name)
                observed[n,'extends'] += 1
                long = w[0]+''.join(str(i*e % 4) for i in range(1,5))+w[1:]
                z = long
                for label in r['schedule']:
                    z = update(name,z,int(label)+4 if label!='0' else 0)
                for i in range(1,5):
                    for _ in range(period):
                        z = update(name,z,i)
                require(z==long, 'inserted schedule did not close')
        else:
            # Here every station label has to be usable while both endpoints hold.
            require(not r['start'] and not r['schedule'], 'unexpected negative sample')
            states = ['0'+str(e)+''.join(w) for w in product(DIGITS, repeat=n-2)]
            graph = {s:[update(name,s,i) for i in range(n)] for s in states}
            require(not fair(states,graph,n), 'missed a fair loop')
    expected = {(n,r,e) for n in (5,7,9)
                for r in (cohort if n!=9 else set(cohort)-covered[5]) for e in range(4)}
    require(keys==expected and len(rows)==len(keys), 'seam denominator')
    require(covered[7]==set(cohort)==covered[5] | covered[9], 'missing length class')
    require([(observed[n,'loop'],observed[n,'extends'],len(covered[n])) for n in (5,7,9)]
            ==[(832,792,272),(1152,1088,288),(64,40,16)], 'seam counts')
    require(sum(r['n']=='5' and r['edge']=='0' and int(r['single_return'])>0 for r in rows)==256,
            'uniform reset count')
    print('Verified 2304 registered seams, 64 follow-ups and 1920 insertions.',flush=True)


def check_rewrites(data, cohort):
    paths = json.loads(data['rewrites'])
    classes = Counter()
    used = set()
    for name, r in zip(cohort,DictReader(data['extension']),strict=True):
        require(name==r['rule'], 'extension list')
        case = r['case']
        classes[case] += 1
        used.add(r['paths'])
        def letter(a):
            return SYMBOLS[((-a if int(r['swap_signs']) else a)+2*int(r['add_two'])) % 4]
        t = {}
        for x,y,z in product(range(4),repeat=3):
            h = int(update(name, f'{x}{y}{z}', 1)[1])
            old = letter(y-x)+letter(z-y)
            new = letter(h-x)+letter(z-h)
            require(t.setdefault(old,new)==new, 'color dependence')
        require(''.join(t[a+b] for a in SYMBOLS for b in SYMBOLS)==r['normalized_outputs'],
                'pair table')
        require(t['++']=='++' and t['--']=='--' and {t['AB'],t['BA']}=={'++','--'},
                'sign interaction')
        for e in 'AB':
            for x in '+-':
                if (x=='+') == (e=='A' or case=='aligned'):
                    rest = e+x
                else:
                    rest = x+e
                require(t[x+e]==t[e+x]==rest,'travel direction')
        end = {}
        for initial, seq in paths[r['paths']].items():
            require(initial==seq[0], 'path start')
            for old,new in zip(seq,seq[1:]):
                diff = [i for i,(x,y) in enumerate(zip(old,new,strict=True)) if x!=y]
                require(len(diff)==2 and diff[1]==diff[0]+1, 'nonlocal edit')
                i = diff[0]
                require(t[old[i:i+2]]==new[i:i+2], 'unreachable local transition')
            end[initial]=seq[-1]
        require(end['+-'] in ('AA','BB'), 'absorbing opposed signs')
        if case=='aligned':
            for e,f in [('A','B'),('B','A')]:
                if end.get(e*2)!=f*2:
                    require(end['+'+e*2] in ('+'+f*2,f*2+'+') and
                            end[e*4] in ('+'+f*2+'-','-'+f*2+'+'), 'pair conversion')
        elif case=='opposed':
            require(end['AA']=='BB' and end['BB']=='AA' and end['-+'] in ('AA','BB'),
                    'double marker')
        elif case=='oneway':
            require(end['BB']==end['+-']==end['-+']=='AA','one-way conversion')
            for x in '+-':
                require(end[x+'AA']=='AA'+x and end['AA'+x]==x+'AA', 'traveling pair')
            for w,out in [('AAAAAA','AA++++'),('AAAAA++','A++++++'),('AA+A+','B++++')]:
                require(sorted(end[w])==sorted(out),'last reduction')
        else:
            raise ValueError(case)
    require(classes=={'aligned':168,'opposed':104,'oneway':16}, 'family sizes')
    require(set(paths)==used and len(used)==58, 'unused certificates')
    print('All 288 normalized tables and all 58 path sets checked against original colors.')


def verify(data):
    cohort = [s.split(',')[1] for s in data['passed'][1:] if s.endswith(',1,1')]
    check_rewrites(data,cohort)
    check_seams(data,cohort)
    check_fair(list(DictReader(data['fair'])),cohort)
