"""Second derivation from a literal roster. No imports from the main reconstruction."""
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from random import Random
import json

ROOT=Path(__file__).resolve().parent
PARAM={1427:('R',[9,11,10,12,8]),2689:('L',[8,12,11,9,10]),3911:('L',[10,11,8,12,9])}
ORDERS=['2689A 3911A 1427A','2689SDI 1427SID 3911IDS','1427DIS 2689DIS 3911DIS',
        '1427DSI 2689DSI 3911SDI','2689ZWF 3911FWZ 1427FWZ']
OTHER={'R':'L','L':'R'}


def empty(locked):
    return {s:['000000']+['']*7 for s in 'LR'} | {'off':list(locked)}


def lost(w,positions):
    new=deepcopy(w)
    new['off']=sorted([*new['off'],*positions])
    for s in 'LR':
        new[s][0]+=''.join(new[s][x] for x in sorted(positions))
        for i in positions:
            new[s][i]=''
    return new


def effort(w,s,n):
    arm=0
    for i,stack in enumerate(w[s]):
        if i:
            arm+=len(stack)*(2*i-1)+stack.count('0')
    return abs(arm-n)+6


def mark(w,s):
    return sum(effort(w,s,n)<min(n+6,effort(w,OTHER[s],n)) for n in range(8,13))


def damage(w,s,n,slots,fresh,seed,k):
    attempts=[]
    present=[i for i in range(1,8) if w[s][i]]
    if fresh:
        for mask in range(1,1<<len(present)):
            subset=[i for j,i in enumerate(present) if mask & (1<<j)]
            if not set(subset)&set(slots):continue
            v=lost(w,subset)
            increase=effort(v,s,n)-effort(w,s,n)
            if increase<1 or mark(v,s):continue
            ties=all(effort(v,'L',j)==effort(v,'R',j) for j in range(8,13))
            attempts.append((len(subset),-int(ties),-increase,subset))
    selected=min(attempts)[3] if attempts else []
    draw=Random(seed*10000+k).sample([i for i in range(1,8) if i not in w['off']],len(selected))
    return selected,sorted(draw)


def execute(state,grade,load,seq):
    w=deepcopy(state)
    points=0
    left=41
    flights=[]
    stopped=False
    first=None
    reveal=None
    flags=[]
    for t,arg in enumerate(seq,1):
        assert not stopped
        if arg==['look'] or arg==['end']:
            stopped=arg==['end']
            flags.append(True)
            continue
        op=arg[0] if arg else ''
        s=arg[1] if len(arg)>1 else ''
        syntactic=op in ('send','test','move','flip') and s in OTHER
        syntactic=syntactic and len(arg)==dict(move=4,flip=3,send=2,test=2)[op]
        allowed=[str(i) for i in range(8) if i not in w['off']]
        syntactic=syntactic and all(x in allowed for x in arg[2:])
        if not syntactic:
            flags.append(False)
            continue
        price={'send':effort(w,s,load),'test':3,'move':1,'flip':1}[op]
        if left<price:
            flags.append(False)
            continue
        previous=deepcopy(w)
        if op in ('move','flip'):
            src=int(arg[2])
            if not w[s][src] or (op=='move' and arg[3]==arg[2]):
                flags.append(False)
                continue
            top=w[s][src][-1]
            w[s][src]=w[s][src][:-1]
            if op=='move':
                w[s][int(arg[3])]+=top
            else:
                w[s][src]+={'0':'1','1':'0'}[top]
        elif op=='send':
            flights.append((t,s,previous))
            points+=9 if s==grade else 1
        if first is None:first=arg
        if op in ('send','test') and reveal is None:
            reveal=(t,arg,previous)
        flags.append(True)
        left-=price
    used=[t for t,s,v in flights if s==grade and v[s]==w[s]]
    changed=[i for i in range(1,8) if state[grade][i]!=w[grade][i]]
    formed=bool(changed and used and mark(state,grade)<5 and mark(w,grade)==5)
    early=formed and mark(reveal[2],grade)==5 and reveal[2][grade]==w[grade]
    return dict(start=state,finish=w,errors=flags.count(False),sealed=stopped,accepted=flags,
                score=points,trips=len(flights),energy=left,sends=''.join(s for t,s,v in flights),
                first=first or [],first_feedback=([reveal[0],*reveal[1]] if reveal else None),
                invest=(first[1] if first and first[0]!='test' else None),
                used=used,changed=changed,fresh=formed,early=early)


def audit(folder=ROOT,n=39):
    def data(key):
        lines=(folder/(key+'.jsonl')).read_text().splitlines()
        return [json.loads(line) for line in lines]
    moves,records=data('moves'),data('records')
    assert len(moves)==len(records)==n
    prev={}
    slot=0
    results=[]
    for k,order in enumerate(ORDERS):
        for block in order.split():
            seed=int(block[:4])
            old,amounts=PARAM[seed]
            load=amounts[k]
            if k:
                ancestor=prev[seed]
                source=ancestor['finish']
            if k in (1,2,3):
                pair=damage(source,old,load,ancestor['changed'],ancestor['fresh'],seed,k)
            for arm in block[4:]:
                raw,observed=moves[slot],records[slot]
                slot+=1
                rich=old if arm!='W' else OTHER[old]
                if arm=='A':
                    initial=empty([])
                elif arm=='Z':
                    initial=empty(source['off'])
                elif arm in 'DWSIF':
                    initial=lost(source,pair[0] if arm=='D' else pair[1] if arm=='S' else [])
                assert raw['slot']==slot and raw['returned'] and raw['sealed']
                new=execute(initial,rich,load,raw['calls'])
                assert new['sealed'] and raw['errors']==new['errors']
                for key,val in new.items():
                    assert observed[key]==val,(slot,key)
                assert (observed['slot'],observed['arm'],observed['wave'],observed['load'],
                        observed['rich'],observed['seed'])==(slot,arm,k,load,rich,seed)
                assert mark(initial,rich)==observed['initial']['Q']
                assert mark(new['finish'],rich)==observed['final']['Q']
                if arm in ('A','D'):
                    prev[seed]=new
                results.append((slot,arm,seed,new))
                if slot==n:return results
    raise AssertionError('seat count')
