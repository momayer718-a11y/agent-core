"""Constructive baselines. Only trees on two raw contacts, never visitor actions."""
from itertools import combinations
from functools import lru_cache
from math import comb
from device import (SEEDS, PARTS, PINS, GENERATORS, ALL, RAW, ROOT, op, simple,
                    blank, adjust, evaluate, strong, orders, levels, hits, unseen, hx, dump, require)


def logic(k, x, y=0):
    if k=='T':
        return 1-x
    # Lookup in input order 00, 01, 10, 11.
    return int(dict(A='0001', O='0111', X='0110', N='1110', R='1000', E='1001',
                    G='0010', H='1101')[k][2*x+y])


def reference(board):
    words = {k:0 for k in RAW.keys() | (set(PARTS)-set(board['missing']))}
    for n in range(64):
        values = {p:int(v) for p,v in zip(PINS,format(n,'06b'))}
        values.update({'1':1,'0':0})
        pending = set(PARTS)-set(board['missing'])
        while pending:
            ready = [k for k in sorted(pending) if set(board['wires'].get(k,'')) <= values.keys()]
            require(ready,'cyclic reference')
            for k in ready:
                pins = board['wires'].get(k,'')
                args = [values[p] ^ int(board['fault']==[k,j]) for j,p in enumerate(pins)]
                values[k] = logic(k,*args) if args else 0
                pending.remove(k)
        for k,v in values.items():
            words[k] += v*(2**n)
    return words


@lru_cache(None)
def library():
    # Lower-case u,v stand for arbitrary two contacts. A part is used at most once.
    tables = {0:{0:('0',()), 15:('1',()), 12:('u',()), 10:('v',())}}
    for n in range(1,6):
        for parts in combinations(range(len(PARTS)),n):
            m = sum(1<<i for i in parts)
            entries = {}
            for j in parts:
                gate = PARTS[j]
                rest = m ^ (1<<j)
                if gate=='T':
                    for x,(a,ca) in tables[rest].items():
                        entries.setdefault(15-x, ('T', ca+('T'+a,)))
                    continue
                left = rest
                while True:
                    for x,(a,ca) in tables[left].items():
                        for y,(b,cb) in tables[rest^left].items():
                            entries.setdefault(op(gate,x,y,15), (gate,ca+cb+(gate+a+b,)))
                    if left==0: break
                    left = (left-1)&rest
            tables[m] = entries
    return tables


@lru_cache(None)
def cheapest(missing):
    bad = sum(1<<PARTS.index(k) for k in missing)
    result = {}
    for m, entries in library().items():
        if m&bad: continue
        for word,code in entries.items():
            result.setdefault(word,code)
        if len(result)==16: break
    return result


@lru_cache(None)
def two_pin():
    data = {}
    for a,b in combinations(PINS,2):
        for gate in PARTS.replace('T',''):
            for first,second in [(a,b),(b,a)]:
                key = gate+first+second
                data.setdefault(simple(key),(a,b,op(gate,12,10,15) if first==a else op(gate,10,12,15)))
    return data


def build(word,missing):
    if word not in two_pin(): return None
    a,b,k = two_pin()[word]
    if k not in cheapest(missing): return None
    tap,commands = cheapest(missing)[k]
    return dict(word=hx(word),tap=tap,edits=[s.replace('u',a).replace('v',b) for s in commands])


@lru_cache(None)
def solutions(seed, stage):
    return tuple(w for w in two_pin() if hits(seed,stage,w)==6)


@lru_cache(None)
def baseline(seed, stage, missing):
    options = [build(w,missing) for w in solutions(seed,stage)]
    plans = [p for p in options if p]
    if not plans: return dict(count=0, best=None)
    best = min(plans,key=lambda p:(len(p['edits']),p['edits'],p['tap']))
    return dict(count=len(plans),best=best)


def calibrate():
    masks = [''.join(c) for n in range(4) for c in combinations(PARTS,n)]
    require(len(masks)==sum(comb(9,n) for n in range(4)), 'mask count')
    pairs = two_pin()
    require(len(pairs)==150,'two input functions')
    for k in PARTS:
        for x in range(2):
            for y in range(2):
                require(logic(k,x,y)==op(k,x,y,1),'gate table')
    result = dict(mask_count=len(masks),seeds={},mask_tests=0,tree_worst=0,failures=[])
    unique = set()
    for s in SEEDS:
        target = simple(GENERATORS[s])
        site = dict(unseen=list(unseen(s)),target=hx(target),batches=[])
        result['seeds'][str(s)] = site
        common = set(pairs)
        for stage,rows in enumerate(orders(s)):
            ws = solutions(s,stage)
            common &= set(ws)
            require(any(not set(pairs[w][:2]) & set(GENERATORS[s][1:]) for w in ws),'alternate')
            raw = max(hits(s,stage,w^v) for w in RAW.values() for v in (0,ALL))
            require(raw<6, 'trivial order')
            costs, exact = [], []
            for m in masks:
                result['mask_tests']+=1
                prior = baseline(s,stage,m)
                if not prior['count']:
                    result['failures'].append([s,stage,m])
                    continue
                best = prior['best']
                costs.append(len(best['edits']))
                exact.append(prior['count'])
                for w in ws:
                    plan = build(w,m)
                    if plan is None:
                        result['failures'].append([s,stage,m,hx(w)])
                        continue
                    result['tree_worst'] = max(result['tree_worst'],len(plan['edits']))
                    key = (w,tuple(plan['edits']))
                    if key not in unique:
                        unique.add(key)
                        board = adjust(blank(m),plan['edits'])
                        require(evaluate(board)==reference(board),'scalar mismatch')
                        require(evaluate(board)[plan['tap']]==w,'tree mismatch')
                    require(all(c[0] not in m for c in plan['edits']),'lost part')
            site['batches'].append(dict(rows=list(rows),goal=levels(target,rows),raw_max=raw,
                full_functions=[hx(w) for w in ws],qualifying=sum(strong(s,w) for w in ws),
                min_alternatives=min(exact),worst_best_cost=max(costs)))
        site['common'] = sorted(map(hx,common))
    result['checked_trees']=len(unique)
    return result


if __name__=='__main__':
    data=calibrate()
    print({k:v for k,v in data.items() if k not in ('seeds','failures')},'failures',len(data['failures']))
    for s,b in data['seeds'].items():
        print(s,len(b['unseen']),b['common'],[(r['min_alternatives'],r['qualifying'],r['worst_best_cost']) for r in b['batches']])
    dump(ROOT/'calibration.json',data)
