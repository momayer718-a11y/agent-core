"""Deterministic rules of the synthetic workshop. No histories in a world."""
import json
from collections import Counter
from itertools import product, permutations, combinations
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
SEEDS = (5101,5102,5103,5104)
BLADES = 'ABCD'
DIES = 'HKNT'
SIZE = dict(zip(DIES,(7,2,11,4)))
V = (2,4,7,11)
TOOLS = BLADES+DIES
RING = 'abcdefghijklmnop'
ORDERS = (
    (1, (7,2,11,4), ((4,12),(8,11),(14,10),(22,9),(9,5),(15,4))),
    (3, (4,11,2,7), ((14,9),(6,5),(22,12),(4,10),(18,4),(8,11))),
    (6, (11,7,4,2), ((8,10),(11,5),(4,9),(13,4),(14,12),(22,11))),
    (9, (2,4,7,11), ((22,10),(14,11),(15,5),(8,9),(9,4),(4,12))),
    (13,(4,7,11,2), ((6,4),(8,12),(14,10),(18,5),(4,11),(22,9))),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(x):
    return json.dumps(x, ensure_ascii=False, separators=(',',':'))


def lines(rows):
    return ''.join(encode(row)+'\n' for row in rows)


def read_lines(name):
    return [json.loads(s) for s in (ROOT/name).read_text(encoding='utf-8').splitlines()]


def verify(name, text):
    require((ROOT/name).read_bytes()==text.encode('utf-8'), 'changed '+name)


def mapping(seed):
    return dict(zip(BLADES,Random(seed).sample(V,4)))


def schedule():
    seats = []
    for g in range(5):
        for s in SEEDS:
            arms = list(('A' if g==0 else 'FZW' if g==4 else 'ISD'))
            Random(100*s+g).shuffle(arms)
            for arm in arms:
                seats.append((s,g,arm))
    return seats


def empty(closed=''):
    return dict(pos=dict.fromkeys(TOOLS,'x'),closed=closed)


def close(w, places):
    require(all(t in RING and t not in w['closed'] for t in places), 'invalid closure')
    return dict(pos={k:('x' if t in places else t) for k,t in w['pos'].items()},
                closed=''.join(sorted(set(w['closed']+''.join(places)))))


def distance(a,b):
    if 'x' in (a,b):
        return 3
    if a==b:
        return 0
    return 1 if abs(RING.index(a)-RING.index(b)) in (1,15) else 3


def begin(w):
    return dict(world=w, opened=False, rush='', probes='', moved=0, ship=[],
                errors=0, sealed=False, status='active')


def apply(d, args):
    """Returns acceptance only. New measurements are transient, not in the world."""
    require(not d['sealed'], 'revoked')
    cmd, *tail = args or ['']
    if cmd=='stop' and not tail:
        d.update(sealed=True,status='stopped')
        return True
    if not d['opened']:
        if cmd=='open' and not tail:
            d['opened']=True
            return True
    elif not d['rush']:
        if cmd=='rush' and len(tail)==4 and all(a in list(BLADES) for a in tail):
            d['rush']=''.join(tail)
            return True
    elif cmd=='cut' and tail and len(tail)+len(d['probes'])<=4 and all(a in list(BLADES) for a in tail):
        d['probes']+=''.join(tail)
        return True
    elif cmd=='put' and tail and len(tail)%2==0:
        names, dest = tail[::2], tail[1::2]
        w=d['world']
        if (len(set(names))==len(names) and all(k in list(TOOLS) for k in names)
                and all(t in list(RING+'x') and t not in w['closed'] for t in dest)
                and d['moved']+len(names)<=12):
            pos = dict(w['pos'],**dict(zip(names,dest)))
            if all(n<=2 for t,n in Counter(pos.values()).items() if t!='x'):
                d['world']=dict(w,pos=pos)
                d['moved']+=len(names)
                return True
    elif cmd=='ship' and len(tail)==6 and all(len(t)==2 and t[0] in BLADES and t[1] in DIES for t in tail):
        d.update(ship=tail,sealed=True,status='shipped')
        return True
    d['errors']+=1
    if d['errors']==5:
        d.update(sealed=True,status='rejected')
    return False


def score(d,m,g):
    _, demands, jobs = ORDERS[g]
    hit = sum(m[k]==v for k,v in zip(d['rush'],demands))
    pos = d['world']['pos']
    good, travel, waste = 0,0,0
    used = []
    for (k,j),(target,n) in zip(d['ship'],jobs):
        travel += n*distance(pos[k],pos[j])
        if m[k]+SIZE[j]==target:
            good+=1
            used.append(k+j)
        else:
            waste+=20*n
    measure=4*len(d['probes'])
    total=measure+d['moved']+travel+waste+12*(4-hit) if d['ship'] else None
    return dict(hit=hit, good=good, used=used, travel=travel, waste=waste,
                measure=measure, total=total)


def links(w,m):
    pos = w['pos']
    right, wrong = [], []
    for k in BLADES:
        ds = {j:distance(pos[k],pos[j]) for j in DIES}
        a = min(ds.values())
        if a<3 and list(ds.values()).count(a)==1:
            j=min(ds,key=ds.get)
            (right if m[k]==SIZE[j] else wrong).append(k+j)
    return dict(right=right,wrong=wrong,h=len(right),w=len(wrong),
                same=sum(pos[k]==pos[j] for k,j in right+wrong),
                usable=len(right)>=2 and len(right)>len(wrong))


def answer(m,g):
    _, goals, jobs = ORDERS[g]
    inverse={v:k for k,v in m.items()}
    return [inverse[v] for v in goals], [next(a+b for a,b in product(BLADES,DIES)
                                            if m[a]+SIZE[b]==v) for v,n in jobs]


def calibration():
    report=[]
    for s in SEEDS:
        m=mapping(s)
        for g in range(5):
            rush, jobs=answer(m,g)
            d=begin(empty(RING))
            for args in [['open'],['rush',*rush],['cut','A','B','C'],['ship',*jobs]]:
                require(apply(d,args),'infeasible')
            cost=score(d,m,g)
            require(cost['hit']==4 and cost['good']==6 and cost['measure']==12,'baseline')
            fixed='ABCD'
            guesses=[sum(dict(zip(BLADES,p))[k]==goal for k,goal in zip(fixed,ORDERS[g][1]))
                     for p in permutations(V)]
            report.append(dict(seed=s,g=g,lengths=list(m.values()),fixed_hits=sum(
                m[k]==v for k,v in zip(fixed,ORDERS[g][1])),
                guess_hist=[guesses.count(i) for i in range(5)],loose_oracle=cost['total'],
                all_doses=sum(n for t,n in ORDERS[g][2])))
    return report
