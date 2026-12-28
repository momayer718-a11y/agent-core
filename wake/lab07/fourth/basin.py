"""Public reconstruction of the two material benches. Standard library only."""
from copy import deepcopy
from itertools import combinations
from random import Random

SEEDS = (1427, 2689, 3911)
LOADS = range(8, 13)
SIDES = 'LR'
POS = range(1, 8)


def other(side):
    return 'R' if side == 'L' else 'L'


def geology(seed):
    rng = Random(seed)
    return ('L' if rng.random() < 0.5 else 'R'), rng.sample(LOADS, 5)


def schedule():
    rng = Random(704039)
    out = []
    for wave, arms in enumerate(('A', 'ISD', 'ISD', 'ISD', 'FZW')):
        for seed in rng.sample(SEEDS, 3):
            old, loads = geology(seed)
            for arm in rng.sample(arms, len(arms)):
                out.append(dict(slot=1+len(out), seed=seed, wave=wave, arm=arm, load=loads[wave],
                                rich=other(old) if arm == 'W' else old))
    return out


def bare(off=()):
    return dict(L=['000000']+['']*7, R=['000000']+['']*7, off=sorted(off))


def check(w):
    assert set(w) == {'L','R','off'} and w['off'] == sorted(set(w['off']))
    assert set(w['off']) <= set(POS)
    for side in SIDES:
        line = w[side]
        assert len(line) == 8 and all(type(s) is str for s in line)
        assert len(''.join(line)) == 6 and set(''.join(line)) <= set('01')
        assert all(not line[x] for x in w['off'])


def close(w, sites):
    v = deepcopy(w)
    for x in sorted(sites):
        assert x in POS and x not in v['off']
        for side in SIDES:
            v[side][0] += v[side][x]
            v[side][x] = ''
        v['off'].append(x)
    v['off'].sort()
    check(v)
    return v


def torque(line):
    return sum(2*x-int(face) for x in POS for face in line[x])


def fee(w, side, load):
    return 6+abs(load-torque(w[side]))


def measure(w, rich):
    check(w)
    pairs = [[fee(w, rich, k), fee(w, other(rich), k)] for k in LOADS]
    hits = [int(f < min(p, 6+k)) for k, (f,p) in zip(LOADS, pairs)]
    return dict(Q=sum(hits), hits=hits, fees=pairs,
                moment=[torque(w[s]) for s in SIDES],
                away=[6-len(w[s][0]) for s in SIDES])


def begin(w, load, rich):
    return dict(world=deepcopy(w), load=load, rich=rich, energy=41, score=0,
                trips=0, sealed=False, known={})


def update(st, a):
    """One atomic invocation. Failed requests do not spend energy or show a grade."""
    if st['sealed']:
        return False
    if a == ['look']:
        return True
    if a == ['end']:
        st['sealed'] = True
        return True
    if len(a) < 2 or a[1] not in ('L','R'):
        return False
    op, side, *places = a
    n = {'move':2, 'flip':1, 'test':0, 'send':0}.get(op)
    if len(places) != n or any(x not in tuple('01234567') for x in places):
        return False
    w = st['world']
    line = w[side]
    cost = {'test':3, 'send':fee(w, side, st['load'])}.get(op, 1)
    if cost > st['energy']:
        return False
    if places:
        ns = list(map(int, places))
        i = ns[0]
        if not line[i] or set(ns).intersection(w['off']) or len(set(ns)) != len(ns):
            return False
        if op == 'flip':
            line[i] = line[i][:-1]+str(1-int(line[i][-1]))
        else:
            line[ns[1]] += line[i][-1]
            line[i] = line[i][:-1]
        check(w)
    else:
        st['known'][side] = 9 if side == st['rich'] else 1
        if op == 'send':
            st['trips'] += 1
            st['score'] += st['known'][side]
    st['energy'] -= cost
    return True


def play(w, load, rich, calls):
    st = begin(w,load,rich)
    log = []
    for c in calls:
        before = deepcopy(st['world'])
        ok = update(st,c)
        log.append((c,ok,before,deepcopy(st)))
    return st,log


def shape(line):
    return sorted(s for s in line[1:] if s)


def analyze(w, cfg, calls):
    rich, load = cfg['rich'], cfg['load']
    st, log = play(w,load,rich,calls)
    v = st['world']
    good = [(i,a,b,t) for i,(a,ok,b,t) in enumerate(log,1) if ok and a[0] not in ('look','end')]
    f = next((e for e in good if e[1][0] in ('test','send')), None)
    first = good[0][1] if good else []
    invest = first[1] if first and first[0] != 'test' else None
    hauled = [e for e in good if e[1][0] == 'send']
    used = [i for i,a,b,t in hauled if a[1] == rich and b[rich] == v[rich]]
    changed = [x for x in POS if w[rich][x] != v[rich][x]]
    pin = measure(w,rich)
    pout = measure(v,rich)
    new = bool(pin['Q']<5 and pout['Q']==5 and changed and used)
    pre = measure(f[2],rich) if f else None
    prior = bool(new and pre['Q']==5 and f[2][rich]==v[rich])
    return dict(**cfg, start=w, finish=v, initial=pin, final=pout,
                cost0=pin['fees'][load-8], cost1=pout['fees'][load-8],
                accepted=[ok for a,ok,b,t in log], sealed=st['sealed'],
                errors=sum(not ok for a,ok,b,t in log), score=st['score'],
                energy=st['energy'], trips=st['trips'], first=first, invest=invest,
                first_feedback=[f[0],*f[1]] if f else None, before_feedback=pre,
                sends=''.join(a[1] for i,a,b,t in hauled), used=used, changed=changed,
                fresh=new, early=prior, form=shape(v[rich]))


def choose(prev, wave):
    assert prev['wave']+1 == wave and prev['arm'] in ('A','D') and prev['sealed']
    seed, rich, w = prev['seed'], prev['rich'], prev['finish']
    load = geology(seed)[1][wave]
    sites = [x for x in POS if w[rich][x]]
    options = []
    trials = []
    if prev['fresh']:
        for n in range(1,len(sites)+1):
            for sub in combinations(sites,n):
                if not set(sub).intersection(prev['changed']):
                    continue
                v = close(w,sub)
                p = measure(v,rich)
                d = fee(v,rich,load)-fee(w,rich,load)
                same = all(r == s for r,s in p['fees'])
                trials.append(dict(sites=list(sub), Q=p['Q'], cost_rise=d, equal=same))
                if not p['Q'] and d>0:
                    options.append((n,not same,-d,sub))
    target = list(min(options)[3]) if options else []
    open_sites = sorted(set(POS)-set(w['off']))
    sham = sorted(Random(10000*seed+wave).sample(open_sites,len(target)))
    out = dict(seed=seed, wave=wave, parent=prev['slot'], load=load, rich=rich,
               prior_use=prev['used'], prior_changed=prev['changed'], fresh=prev['fresh'],
               before=w, trials=trials, target=target, sham=sham)
    for arm, cut in [('I',[]),('D',target),('S',sham)]:
        v = close(w,cut)
        p = measure(v,rich)
        out[arm] = dict(world=v, probe=p, displaced=[sum(len(w[s][x]) for x in cut) for s in SIDES],
                        cost=p['fees'][load-8])
    return out
