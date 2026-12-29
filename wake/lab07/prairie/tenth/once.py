"""After the first use of an unfamiliar route. Natural schedules and explicit interventions."""
from collections import Counter,namedtuple
from itertools import permutations
from functools import cache
from bed import Bed,BETA,EDGES,at,pack,unpack,read,tsv,cycle,loss,encode,live
from cohort import Study,NEVER,convert,string,tags
from summaries import combined

OPEN = ('id initial old day used before absent next received go ordinary another loop idle '
        'sW strict_wins alarm counter morning move idle_again quiet_gap retired')
AFTER = ('id first stable orbit s natural first_lock stable_lock orbit_lock s_lock locked '
         'first_skip stable_skip orbit_skip s_skip skipped lock_move skip_move')
LOC = ('id tried within grid wet action price gains losses tied_good tied_bad')
PAIR = ('id increment placed action price move first stable orbit gap change')
Case = namedtuple('Case','first stable key s')
Alarm = namedtuple('Alarm','code proof morning move idle')


class Restricted(Bed):
    def __init__(self,bed,old):
        super().__init__(*bed.spec)
        self.allowed = old

    @cache
    def choose(self,h):
        fees = {m:p for m,p in self.price(h).items() if m in self.allowed}
        return min(fees,key=fees.get) if fees else '-'


def diagnose(study,h):
    tr = study.b.roll(h)
    r = loss(tr)
    first = r.first if r.failed==1 else 1
    if not r.stable:
        return Case(first,0,pack(min(cycle(tr))),'-')
    s,_ = study.gaps(cycle(tr))
    return Case(first,r.stable,pack(min(cycle(tr))),string(s.gap))


def good(c):
    return c.s not in ('inf','-')


def proof(parents,h):
    chain = []
    while parents[h][0] is not None:
        h,gap = parents[h]
        chain.append(gap)
    return ','.join(map(str,[parents[h][1],*chain[::-1]]))


def alarm(study,W,old,g):
    # Start by omitting the delivery. An ordinary tail tests every possible last omission.
    agenda = list(W)
    seen = {h:(None,i) for i,h in enumerate(agenda)}
    alarm = None
    idle = False
    for h in agenda:
        tr,outcome,_ = study.single(h)
        assert not outcome.failed
        idle |= '-' in tr.moves
        if not alarm:
            first = next((i for i,m in enumerate(tr.moves,1) if m!='-' and m not in old),0)
            if first:
                alarm = (proof(seen,h),first,tr.moves[first-1])
        for i,z in enumerate(tr.states):
            if i<tr.mu and i<g or z in seen:
                continue
            distance = i
            if distance<g and g!=NEVER:
                period = len(cycle(tr))
                distance += period*((g-i+period-1)//period)
            seen[z] = h,distance
            agenda.append(z)
    if alarm:
        return Alarm('yes',*alarm,int(idle))
    return Alarm('no','.',0,'-',int(idle))


def quiet(study,W,old,gap):
    if gap=='inf':
        return ('.','.',0,'.','.'),'.'
    a = alarm(study,W,old,gap)
    if a.code=='no':
        return a,gap
    if alarm(study,W,old,NEVER).code=='yes':
        return a,'inf'
    # All recurring edges have now been accepted. Search the finite transient cutoffs.
    lo,hi = gap,(study.b.max//3+1)**5*(study.b.max+1)
    while hi-lo>1:
        mid = (lo+hi)//2
        if alarm(study,W,old,mid).code=='no':
            hi = mid
        else:
            lo = mid
    return a,hi


def relocate(n,study,y,z,raw):
    b = study.b
    inc = tuple(v-u for v,u in zip(y,z))
    assert sum(inc)>0 and min(inc)>=0
    cc = Counter()
    rows = []
    slow = EDGES.index(b.slow)
    for p in sorted(set(permutations(inc))-{inc}):
        cc['tried'] += 1
        s = tuple(m+n for m,n in zip(z,p))
        if max(s)>b.max:
            continue
        cc['within'] += 1
        if any(v%3 for i,v in enumerate(s) if i!=slow):
            continue
        cc['grid'] += 1
        if not all(bool(v)==bool(u) for v,u in zip(y,s)):
            continue
        cc['wet'] += 1
        action = int(b.choose(y)==b.choose(s))
        price = int(b.price(y)==b.price(s))
        cc['action'] += action
        cc['price'] += price
        assert sum(y)==sum(s) and (not price or action)
        alt = diagnose(study,s)
        tag = ('tied_good' if good(raw) else 'gains') if good(alt) else (
            'losses' if good(raw) else 'tied_bad')
        cc[tag] += 1
        rows.append((n,pack(p),pack(s),action,price,b.choose(s),*alt,tag))
    return (n,*(cc[k] for k in LOC.split()[1:])),rows


def sample(e,d,p,hits):
    n = int(d['id'])
    b = Bed(*convert(e))
    pre = b.roll((b.max,)*6,True)
    normal = b.roll(cycle(pre)[int(e['cut'])])
    old = set(pre.moves+normal.moves)-{'-'}
    h = unpack(e['before'])
    assert h==cycle(normal)[int(e['phase'])]
    W = b.roll(b.day(h,True))
    assert tags(b,W,pre,normal,e)==d['fresh']!='-'
    i = next(k for k,m in enumerate(W.moves) if m!='-' and m not in old)
    assert i<int(e['first'])-1
    x,move = W.states[i],W.moves[i]
    z,y = b.day(x,True),b.day(x)
    assert y==at(W,i+1)
    left = b.roll(y)
    others = [m for m in left.moves[:left.mu] if m!='-' and m not in old]
    recurring = [m for m in left.moves[left.mu:] if m!='-' and m not in old]
    usage = 'cycle' if recurring else 'transient' if others else 'once'
    plain = Study(b)
    actual = diagnose(plain,y)
    assert actual.key==d['w_key'] and str(actual.s)==p['sW']
    detect,minimum = quiet(plain,cycle(W),old,actual.s)
    retired = int(usage=='once' and detect[0]=='no')
    progress = (n,d['initial'],''.join(k for k in BETA if k in old),i+1,move,pack(x),pack(z),pack(y),
                pack(tuple(k-v for k,v in zip(y,z))),b.choose(y),usage,len(others),len(recurring),
                left.moves.count('-'),actual.s,hits[n],*detect,minimum,retired)
    restricted = Restricted(b,old)
    U = b.roll(b.day(h))
    assert restricted.roll(b.day(h))==U and not live(restricted.day(h,True))
    locked = diagnose(Study(restricted),y)
    skipped = diagnose(plain,z)
    after = (n,*actual,int(good(actual)),*locked,int(good(locked)),*skipped,int(good(skipped)),
             restricted.choose(y),b.choose(z))
    tally,pairs = relocate(n,plain,y,z,actual)
    return progress,after,tally,pairs


def tables():
    hits = Counter(int(e['id']) for e in read('matches.tsv') if e['reason']=='hold')
    opening,after,counts,perms = [],[],[],[]
    for e,d,f,p,q in combined():
        if e['joint']!='1':
            continue
        a,b,c,items = sample(e,d,p,hits)
        opening.append(a)
        after.append(b)
        counts.append(c)
        perms.extend(items)
        Bed.choose.cache_clear()
        Bed.step.cache_clear()
        Restricted.choose.cache_clear()
    assert len(opening)==718
    return {'opening.tsv':tsv(OPEN,opening),'closing.tsv':tsv(AFTER,after),
            'eligible.tsv':tsv(LOC,counts),'placed.tsv':tsv(PAIR,perms)}
