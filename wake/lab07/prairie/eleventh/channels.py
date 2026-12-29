"""Six channels, two transports. The return water sees only the wet graph."""
from collections import namedtuple
from csv import DictReader
from fractions import Fraction
from functools import cache
from itertools import permutations
from pathlib import Path

BASE = Path(__file__).resolve().parent
EDGE = 'abcdxe'
CHAINS = [''.join(p) for p in permutations(EDGE) if EDGE.index(p[0])<EDGE.index(p[-1])]
ROADS = dict(L=(0,2), R=(1,3), P=(0,4,3), Q=(1,4,2), I=(5,))
CROSS = dict(X=(4,), U=(0,1), D=(2,3), V=(0,5,3), W=(2,5,1))
ZERO = (0,)*6
Trace = namedtuple('Trace','states moves start')
Frame = namedtuple('Frame','n source rig pre normal broken plain rescue old')
Stats = namedtuple('Stats','first steady wet use first_loss bad length')


def read(name):
    with (BASE/name).open() as f:
        yield from DictReader(f,delimiter='\t')


def table(names,items):
    headers = names.split()
    rows = ['\t'.join(headers)]
    for record in items:
        assert len(record)==len(headers)
        rows.append('\t'.join(map(str,record)))
    return '\n'.join(rows)+'\n'


def pack(h):
    return ''.join('0123456789ABCDEF'[v] for v in h)


def unpack(s):
    return tuple(int(v,16) for v in s)


def wet(h):
    return tuple(int(bool(v)) for v in h)


def connected(h):
    return any(all(h[i] for i in p) for p in CROSS.values())


def legal(h,m):
    return all(h[i] for i in ROADS[m])


@cache
def current(mask,plug=False):
    # Left and right potentials fixed at 1 and 0. With one exterior port plugged,
    # the common potential 1 balances all interior nodes (isolated islands arbitrary).
    a,b,c,d,x,e = mask
    ds,dt = a+b+e,c+d+e
    det = ds*dt-e*e
    if plug:
        r = s = t = Fraction(1)
    else:
        r = Fraction(0)
        if det:
            s = Fraction(dt*a+e*c,det)
            t = Fraction(ds*c+e*a,det)
        else:
            # One isolated node may accompany a live two-edge path at the other.
            s = Fraction(a,ds) if ds else r
            t = Fraction(c,dt) if dt else r
    assert ds*s==a+b*r+e*t and dt*t==c+d*r+e*s
    flux = a*(1-s),b*(s-r),c*(1-t),d*(t-r),x*(1-r),e*abs(s-t)
    assert all(0<=v<=1 for v in flux)
    assert flux[0]+flux[2]==flux[1]+flux[3]
    return flux


@cache
def coating(mask,dose=2,plug=False):
    return tuple(int(dose*v) for v in current(mask,plug))


def discharge(h):
    a,_,c,_,x,_ = current(wet(h))
    return a+c+x


class Rig:
    def __init__(self,row):
        self.spec = tuple(row[k] for k in 'H q chain slow wear j l t'.split())
        self.H = int(row['H'])
        self.cap = 3*self.H
        self.feed = 3*int(row['q'])
        self.chain = CHAINS[int(row['chain'])]
        self.wear = tuple(int(row['wear']) if k==row['slow'] else 3 for k in EDGE)
        self.contacts = tuple((EDGE.index(a),EDGE.index(b)) for a,b in zip(self.chain,self.chain[1:]))
        i,j = 30*int(row['j'])+3,30*int(row['l'])+9
        self.base = tuple(30*self.H+max(0,k) for k in (-i,i,j,-j))+(0,60*self.H+30*int(row['t'])+15)
        self.prices = {}
        self.transitions = {}

    def menu(self,h,paths=ROADS):
        if paths is ROADS and h in self.prices:
            return self.prices[h]
        costs = {m:sum(self.base[k]+10*h[k] for k in p) for m,p in paths.items() if all(h[k] for k in p)}
        if paths is ROADS:
            assert len(set(costs.values()))==len(costs)
            self.prices[h] = costs
        return costs

    def choose(self,h,ban=''):
        fees = self.menu(h)
        return min((m for m in fees if m not in ban),key=fees.get,default='-')

    def step(self,h,m,paint=ZERO,alpha=False):
        key = h,m,paint,alpha
        if key in self.transitions:
            return self.transitions[key]
        assert m=='-' or legal(h,m)
        path = ROADS.get(m,())
        raw = [max(0,v+self.feed*((k in path)+(alpha and k==4))+paint[k]-self.wear[k])
               for k,v in enumerate(h)]
        offered = [3*max(0,(v-self.cap)//6) for v in raw]
        for i,j in self.contacts:
            raw[i] += offered[j]
            raw[j] += offered[i]
        out = tuple(min(v,self.cap) for v in raw)
        self.transitions[key] = out
        return out

    def run(self,h,coat=None,ban='',alpha=False):
        seen,word = {},[]
        while h not in seen:
            seen[h] = len(word)
            m = self.choose(h,ban)
            if alpha:
                cross = self.menu(h,CROSS)
                assert m in 'LRI' and min(cross,key=cross.get)=='X'
            word.append(m)
            h = self.step(h,m,coat(h) if coat else ZERO,alpha)
        assert len(seen)<=(self.cap+1)**6
        return Trace(tuple(seen),''.join(word),seen[h])


def loop(tr):
    return tr.states[tr.start:]


def encode(tr):
    return tr.moves[:tr.start]+'|'+tr.moves[tr.start:]


def day(tr,k):
    return tr.states[k] if k<tr.start else loop(tr)[(k-tr.start)%len(loop(tr))]


def film(h):
    return coating(wet(h))


def cap_outlet(h):
    return coating(wet(h),plug=True)


def drain(h):
    # Let the water travel, collect all deposits outside the tubes.
    coating(wet(h))
    return ZERO


def measure(tr,m):
    alive = [connected(h) for h in tr.states]
    holes = [i for i,on in enumerate(alive,1) if not on]
    first = next((i for i,k in enumerate(alive,1) if k),0)
    steady = 1+max(holes,default=0) if all(alive[tr.start:]) else 0
    ok = [legal(h,m) for h in loop(tr)]
    wetness = 'all' if all(ok) else 'part' if any(ok) else 'none'
    uses = tr.moves[tr.start:].count(m)
    return Stats(first,steady,wetness,uses,holes[0] if holes else 0,sum(not v for v in alive[tr.start:]),len(ok))


def can_start(rig,h,allow):
    todo,seen = [h],{h}
    assert not connected(h)
    for s in todo:
        for m in rig.menu(s):
            if m in allow:
                t = rig.step(s,m)
                if connected(t):
                    return True
                if t not in seen:
                    todo.append(t)
                    seen.add(t)
    return False


def from_input(row):
    rig = Rig(row)
    pre = rig.run((rig.cap,)*6,alpha=True)
    normal = rig.run(loop(pre)[int(row['cut'])])
    assert all(s[4] for s in normal.states)
    routing = set(normal.moves[normal.start:])
    assert routing & set('PQ') and routing & set('LRI')
    assert any(len({rig.choose(h[:4]+(z[4],h[5])) in 'PQ' for z in loop(normal)})==2 for h in loop(normal))
    start = loop(normal)[int(row['phase'])]
    assert pack(start)==row['before']
    broken = rig.step(start,'-')
    assert not connected(broken)
    plain = rig.run(broken)
    old = set(pre.moves+normal.moves)-{'-'}
    assert old==set(row['old'])
    i = next(k for k,m in enumerate(plain.moves) if m not in old|{'-'})
    rescue = plain.moves[i]
    score = measure(plain,rescue)
    assert (str(score.first),str(score.steady),str(i+1),rescue)==tuple(row[k] for k in 'first stable day used'.split())
    assert i+1<score.first and score.steady
    assert pack(plain.states[i])==row['at_use'] and pack(day(plain,i+1))==row['after_use']
    choices = set(rig.menu(broken))
    assert old & choices and not can_start(rig,broken,old)
    for m in old & choices:
        keep = tuple(v if k in ROADS[m] else 0 for k,v in enumerate(broken))
        assert not can_start(rig,keep,ROADS)
    assert (choices=={'I'})==int(row['main']) and row['joint']=='1'
    use_again = set(plain.moves[i+1:])-old-{'-'}
    item = 'cycle' if set(plain.moves[plain.start:])-old-{'-'} else 'transient' if use_again else 'once'
    assert row['ordinary']==item
    return Frame(int(row['id']),row,rig,pre,normal,broken,plain,rescue,old)


def frames():
    unique = {}
    for row in read('starts.tsv'):
        frame = from_input(row)
        k = frame.rig.spec,row['before']
        # Group references point to the larger parent table and may lie outside
        # this subset. Check the partition by material and day, not by row position.
        assert unique.setdefault(k,int(row['initial']))==int(row['initial'])
        yield frame
    assert len(unique)==len(set(unique.values()))==593
