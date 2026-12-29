"""Local mount wear. Each nibble stores one direction or an integer load."""
from collections import Counter
from functools import lru_cache
from rings import TRIPLES, D, read, table, group_list, readout, endtype, transform
from relay import split

ONE=0x11111111
HIGH=ONE*8
NUM='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_~'
PLUS='ABCDEFGH'
MINUS='IJKLMNOP'
STRONG=PLUS+MINUS
KINDS={'S':'+','T':'-','+':'+','-':'-','zero':'z','stop':'x','other':'o'}
LIMIT=4096
WORDS={transform(D,i,d) for i in range(8) for d in (1,-1)}


def digits(s):
    return int(s.replace('.','8')[::-1],16)


def text(x):
    return f'{x:08x}'[::-1].replace('8','.')


def nonzero(x):
    return (x | (x>>1) | (x>>2) | (x>>3)) & ONE


def shift(x,k):
    # Send the extra load at i to i+k, only on the initial transfer.
    return ((x<<(4*k)) & 0xffffffff) | (x>>(32-4*k))


def can_charge(e,limit):
    # Bits at 4*i for the stations strictly below the fixed threshold.
    return ONE^(((e+(8-limit)*ONE)&HIGH)>>3)


def show(mask):
    return ''.join(str(i) for i in range(8) if mask&(1<<(4*i))) or '-'


def token(n):
    return NUM[n] if n<len(NUM) else f'!{n}!'


def inherited(h,goal):
    return any(h[k::2]==goal[k::2] for k in (0,1))


def classify(h):
    return (PLUS if readout(h)=='S' else MINUS)[int(h[0])]


def lamp(code):
    if code in PLUS:
        return 'S'
    if code in MINUS:
        return 'T'
    return code


class Tool:
    def __init__(self,code):
        d=[None]*4096
        for trio,value in zip(TRIPLES,code,strict=True):
            d[digits(trio)]=digits(value)
        self.data=d

    @lru_cache(maxsize=300000)
    def press(self,y):
        d=self.data
        w=(y<<4)|(y>>28)|((y&15)<<36)
        return (d[w&4095] | d[(w>>4)&4095]<<4 | d[(w>>8)&4095]<<8 |
                d[(w>>12)&4095]<<12 | d[(w>>16)&4095]<<16 |
                d[(w>>20)&4095]<<20 | d[(w>>24)&4095]<<24 | d[(w>>28)&4095]<<28)

    def run(self,start,L,offset=0):
        advance=self.press
        bias=(8-L)*ONE
        h=digits(start)
        e=0
        seen={}
        history=[]
        used=[]
        while (h,e) not in seen:
            if len(history)>=LIMIT:
                return history,used,None
            seen[h,e]=len(history)
            history.append((h,e))
            # Loads are in 0..7. The top bit of each sum tests e>=L.
            ready=ONE^((((e+bias)|h)&HIGH)>>3)
            used.append(ready)
            closed=ONE-ready
            visible=(h&(ready*7))|(closed<<3)
            p=advance(visible)
            wear=nonzero(h^p)&ready
            if offset and len(history)==1:
                assert ready==ONE
                wear=shift(wear,offset)
            cool=closed&(((e+7*ONE)&HIGH)>>3)
            e=e+ready+wear-cool
            h=p
        return history,used,seen[h,e]


@lru_cache(maxsize=40000)
def cycle_grade(frames,activity):
    if len(set(frames))==1 and readout(frames[0]) in 'ST':
        if all(not (x&y) for x,y in zip(activity,activity[1:]+activity[:1])):
            return classify(frames[0])
    return KINDS[endtype(list(frames))]


def details(machine,h,g,L,k,previous):
    route,used,t=machine.run(h,L,k)
    if t is None:
        return '?',LIMIT,0,None
    p=len(route)-t
    frames=tuple(text(x) for x,e in route[t:])
    support=tuple(used[t:])
    label=cycle_grade(frames,support)
    if label not in STRONG:
        return label,t,p,None
    target=frames[0]
    before=inherited(h,target)
    anyprior=any(inherited(h,word) for word in WORDS)
    old=previous[g-1]
    overlap=sum(1 for x,y in zip(used[:t],used[1:t+1]) if x&y)
    actual=[set(target[i] for i in range(8) if mask&(1<<(4*i))) for mask in support]
    fresh=all(a.isdisjoint(b) for a,b in zip(actual,actual[1:]+actual[:1]))
    story=(g,L,k,h,old,target,t,p,int(before),int(anyprior),overlap,int(fresh),
           ','.join(map(show,support)),','.join(text(e) for x,e in route[t:]))
    return label,t,p,story


def clear_seats(machine,target,L):
    path,activity,t=machine.run(target,L)
    assert t is not None and len(path)==t+1
    x,e=path[-1]
    assert x==HIGH and e==0
    return t


def score_row(g,L,k,summary):
    return (g,L,k,summary['latest'],summary['longest'],
            *(summary[c] for c in 'ST+-zxo?'))


def head_to_head(a,b,difference,store):
    u,v=lamp(a),lamp(b)
    store['different']+=int(difference)
    if '?' in (u,v):
        store['unknown']+=1
        return
    if not difference:
        assert a==b
    first=u in 'ST'
    second=v in 'ST'
    col=('both' if second else 'lost') if first else ('new' if second else 'none')
    store[col]+=1
    if difference:
        store['moved'+col]+=1
    if first and second:
        store['flip']+=int(u!=v)
        store['changedPhase']+=int(u==v and a!=b)


def trials(g,src,code):
    machine=Tool(code)
    outcomes=[]
    shifts={L:[] for L in range(1,7)}
    keep,stats,matched=[],[],[]
    seen=set()
    shifts_to_try=range(8 if g==7 else 1)
    tally={(L,k):Counter() for L in shifts for k in shifts_to_try}
    changes={(L,k):Counter() for L,k in tally if k}
    for h,old in src:
        pack=[]
        x=digits(h)
        slip=nonzero(x^machine.press(x))
        for L in shifts:
            answers=[]
            for k in shifts_to_try:
                a,t,p,story=details(machine,h,g,L,k,old)
                status=lamp(a)
                tally[L,k][status]+=1
                if p:
                    tally[L,k]['latest']=max(tally[L,k]['latest'],t)
                    tally[L,k]['longest']=max(tally[L,k]['longest'],p)
                if story:
                    keep.append(story)
                    seen.add((L,story[5]))
                if k:
                    head_to_head(answers[0][0],a,shift(slip,k)!=slip,changes[L,k])
                answers.append(a+token(t)+token(p))
            pack.append(answers[0])
            if g==7:
                shifts[L].append((h,*answers[1:]))
        outcomes.append((h,*pack))
    for (L,k),s in tally.items():
        stats.append(score_row(g,L,k,s))
        if k:
            a=changes[L,k]
            matched.append((L,k,*(a[w] for w in
                            'different unknown both lost new none movedboth movedlost movednew movednone flip changedPhase'.split())))
    reset=[(g,L,goal,clear_seats(machine,goal,L)) for L,goal in sorted(seen)]
    data={f'wear{g}.tsv':table('h L1 L2 L3 L4 L5 L6',outcomes)}
    if g==7:
        for L,rows in shifts.items():
            data[f'move{L}.tsv']=table('h k1 k2 k3 k4 k5 k6 k7',rows)
    machine.press.cache_clear()
    return data,keep,stats,matched,reset


def tables():
    codes=dict(group_list())
    src=[(r['h'],r['endings']) for r in read('rings2')]
    assert len(src)==49852
    data={}
    allstats,allkeep,allreset=[],[],[]
    for g in (5,6,7):
        bundle,keep,stats,matched,reset=trials(g,src,codes[g])
        data.update(bundle)
        allstats.extend(stats)
        allkeep.extend(keep)
        allreset.extend(reset)
    data['wear.tsv']=table('g L shift latest period S T plus minus zero stop other cut',allstats)
    data['offset.tsv']=table('L shift different unknown both lost new none movedBoth movedLost movedNew movedNone flip phase',matched)
    data['reset.tsv']=table('g L target blankFrom',allreset)
    split(data,'arrivals','g L shift h old target t period ready anyReady overlap new masks loads',allkeep)
    return data
