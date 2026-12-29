"""Two circular conveyors. Each low bit in a flow represents an early tick."""
from collections import namedtuple

Job = namedtuple("Job","docked supplied shares pad follow")
# A pad is an external mechanical plug, used only as a control.
JOBS = {
    "away":    Job(False,0,False,False,False),
    "empty":   Job(True,0,True,False,False),
    "bypass":  Job(True,1,False,False,False),
    "blocked": Job(False,0,False,True,False),
    "carry":   Job(True,1,True,False,False),
    "follow":  Job(True,1,True,False,True),
}
Traffic = namedtuple("Traffic","departures flow begin period delivery held waited")
Signals = namedtuple("Signals","hooks ports stable read stop")
Result = namedtuple("Result","fall delivered")


def shift(mask,n):
    return ((mask<<1) & ((1<<n)-1)) | (mask>>(n-1))


def loads(n):
    for mask in range(1,1<<n):
        if not mask & shift(mask,n):
            yield mask


def sites(n):
    for u in range(2,n-2):
        for v in range(u+1,n-1):
            yield u,v


def traffic(n,initial,job):
    # At the end of tick zero the single consignment has left the intersection.
    delivered = int(job.docked and job.supplied)
    occupied = int((delivered and job.shares) or job.pad)
    cars = initial
    moved = []
    seen = {}
    while not moved or cars not in seen:
        if moved:
            seen[cars] = len(moved)
        ahead = (cars>>1) | ((cars&1)<<(n-1))
        go = cars if job.follow else cars & ~ahead
        if not moved and occupied:
            go &= ~1
        moved.append(go)
        remaining = cars ^ go
        arrival = shift(go,n)
        assert not remaining & arrival
        cars = remaining | arrival
    start = seen[cars]
    cycle = moved[start:]
    assert n % len(cycle) == 0
    assert all(p.bit_count()==initial.bit_count() for p in cycle)
    # Enough history for the in-flight hooks, then two full revolutions.
    extended = tuple(moved[:start] + cycle*(4*n//len(cycle)))
    flow = tuple(sum(((z>>i)&1)<<t for t,z in enumerate(extended)) for i in range(n))
    return Traffic(extended,flow,start,len(cycle),delivered,occupied,
                   int((initial&1) and not moved[0]&1))


def check_cargo(n,initial,lane,ring):
    # Observer-only tags, applied after computing all moves.
    tags = {i:(ring,i) for i in range(n) if initial>>i&1}
    origin = set(tags.values())
    seen = [set() for _ in range(n)]
    for t,go in enumerate(lane.departures):
        new = {}
        for i,parcel in tags.items():
            crosses = bool(go>>i&1)
            j = (i+1)%n if crosses else i
            if crosses and lane.begin <= t < lane.begin+n:
                assert parcel not in seen[i]
                seen[i].add(parcel)
            assert j not in new
            new[j] = parcel
        assert len(new) == len(tags) == initial.bit_count()
        tags = new
    assert all(s == origin for s in seen)
    return seen


def observe(n,u,v,a,b,free):
    lag = v-u
    stable = max(a.begin,b.begin)+lag
    read = stable+n
    stop = read+n
    assert min(len(lane.departures) for lane in (a,b,free)) >= stop
    pre = (1<<lag)-1
    hooks = (a.flow[u]<<lag) | (free.flow[v]&pre)
    flows = (hooks,a.flow[v],b.flow[v])
    width = (1<<n)-1
    for stream in flows:
        assert (stream>>stable)&width == (stream>>read)&width
    valid = (1<<stop)-1
    return Signals(hooks&valid,tuple(s&valid for s in flows[1:]),stable,read,stop)


def first(event):
    return (event & -event).bit_length()-1


def short_rail(sig):
    # With zero slack, the first unmatched push drops a gate.
    falls = tuple(first(sig.hooks ^ stream) for stream in sig.ports)
    assert max(falls) < sig.read
    counts = tuple((s>>sig.read).bit_count() if t<0 else 0
                   for s,t in zip(sig.ports,falls))
    return Result(falls,counts)


def exchange(op,sig):
    forward = op(sig)
    backward = op(sig._replace(ports=sig.ports[::-1]))
    assert forward.fall == backward.fall[::-1]
    assert forward.delivered == backward.delivered[::-1]
    return forward


def category(pair):
    live,replay = pair
    return ("both" if replay < 0 else "correct") if live<0 else (
            "replay" if replay<0 else "neither")
