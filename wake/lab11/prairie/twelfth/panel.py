"""Event model for the two wheels, traveling obstructions and contact panel."""
from itertools import permutations
from typing import NamedTuple

ORDER = tuple(range(4))
PERMS = tuple(permutations(ORDER))
WIRES = (4,2,7,0,5,3,1,6)
MODES = ("both", "still", "outer", "inner", "bypass")
ZERO = (0,)*4
FULL = (255,)*4


def layouts():
    for a in PERMS:
        for b in PERMS:
            yield a,b


def digits(a):
    return "".join(map(str,a))


class Runner:
    def __init__(self, road):
        self.road = road
        self.small = self.large = 1
        self.place = -1

    def move(self):
        if self.place == -1 and self.small == self.large == 0:
            self.place = 0
        delays = [0]*4
        if 0 <= self.place < len(self.road):
            delays[self.road[self.place]] = 3
            self.place += 1
        self.small = (self.small+1)%3
        self.large = (self.large+1)%5
        return tuple(delays)

    def state(self):
        return self.small,self.large,self.place


class Frame(NamedTuple):
    x: tuple
    y: tuple
    load: tuple


def split(taps, emit, wires=WIRES):
    """These are the only data available to the panel, with local arrival times."""
    returns = tuple(emit[k] for k in wires)
    return Frame(tuple((v+1,v+7) for v in taps),tuple((v+3,v+5) for v in returns),
                 tuple(v+11 for v in returns))


def waves(a,b,mode="both",*,first=ORDER,other=ORDER,wires=WIRES,avoid=None):
    assert mode in MODES
    main,peer = Runner(first+a),Runner(other+b)
    frames = []
    while main.place < len(main.road):
        u,v = main.move(),peer.move()
        if mode in ("still","outer"):
            u = ZERO
        if mode in ("still","inner"):
            v = ZERO
        if avoid is not None:
            u = tuple(0 if i == avoid else z for i,z in enumerate(u))
        frames.append(split(ZERO if mode == "bypass" else u,u+v,wires))
    return frames,(main,peer)


def reference(a,b,**kwargs):
    """Interventions made by the observer, never transmitted to a contact."""
    base,_ = waves(a,b,**kwargs)
    truth = []
    for i in ORDER:
        muted,_ = waves(a,b,avoid=i,**kwargs)
        changes = 0
        for p,q in zip(base,muted,strict=True):
            for j,(live,off) in enumerate(zip(p.y,q.y,strict=True)):
                if live != off:
                    changes |= 1 << j
        truth.append(changes)
    return tuple(truth)


def strike(position, arm, exposed):
    # X has faces at 0 and 1, Y at 1 and 2.
    if arm == "X" and position < 2 and exposed & (1 << position):
        return 1-position
    if arm == "Y" and position > 0 and exposed & (1 << (position+1)):
        return 3-position
    return position


def movement(x,y,exposed):
    events = sorted([(t,"X") for t in x]+[(t,"Y") for t in y])
    assert len(set(t for t,_ in events)) == 4
    value = [0,1,2]
    for _,which in events:
        value = [strike(s,which,exposed) for s in value]
    return tuple(value)


class Panel:
    def __init__(self,seat=1,exposed=15):
        self.seat,self.exposed = seat,exposed
        self.moves = {}
        self.initial = ((seat,)*8,)*4

    def tick(self,state,frame):
        out = []
        for row,x in zip(state,frame.x,strict=True):
            new = []
            for j,(s,y) in enumerate(zip(row,frame.y,strict=True)):
                assert max(x[-1],y[-1]) < frame.load[j] < 16
                pair = x,y
                if pair not in self.moves:
                    self.moves[pair] = movement(x,y,self.exposed)
                new.append(self.moves[pair][s])
            out.append(tuple(new))
        return tuple(out)

    def open_lines(self,state):
        return tuple(sum(1<<j for j,s in enumerate(row) if s == self.seat)
                     for row in state)

    def loads(self,state,frame,remove=-1):
        events = [[] for _ in ORDER]
        for j,t in sorted(enumerate(frame.load),key=lambda pair:pair[1]):
            if j != remove:
                for i,row in enumerate(state):
                    if row[j] == self.seat:
                        events[i].append(t)
        return tuple(map(len,events))

    def trace_back(self,state,frame):
        full = self.loads(state,frame)
        reduced = [self.loads(state,frame,j) for j in range(8)]
        return tuple(sum((full[i]-c[i])<<j for j,c in enumerate(reduced)) for i in ORDER)


def outcomes(lines,truth):
    live = 0
    for mask in truth:
        live |= mask
    miss = local = peer = exact = 0
    for row,own in zip(lines,truth,strict=True):
        miss += (own & ~row).bit_count()
        local += (row & live & ~own).bit_count()
        peer += (row & ~live).bit_count()
        exact += int(row == own)
    return miss,local,peer,exact


def link_string(lines):
    return ".".join(format(v,"02x") for v in lines)
