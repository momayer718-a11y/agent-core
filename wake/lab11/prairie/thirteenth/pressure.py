"""One long consignment, two crossings. No decisions use a car's origin."""
from collections import Counter, namedtuple
from functools import lru_cache
from crossing import emit
from freight import Traffic, loads, sites, shift, observe, category, check_cargo

Profile = namedtuple("Profile","fall units low high")
ARMS = ("clear","a","parallel","b","both")


def lane(n,m,w,j,delay):
    # Use a fixed clock for all traffic records and certify its free tail.
    cars = m
    begin = None
    held = 0
    moves = []
    for t in range(6*n):
        ahead = (cars>>1) | ((cars&1)<<(n-1))
        if t>=delay+w and not cars & ahead and begin is None:
            begin = t
        go = cars & ~ahead
        if delay<=t<delay+w and (go>>j)&1:
            go ^= 1<<j
            held += 1
        stays = cars ^ go
        enters = shift(go,n)
        assert not (stays & enters)
        cars = stays | enters
        moves.append(go)
    assert begin is not None and begin<=3*n
    assert moves[begin:-n]==moves[begin+n:]
    assert all(g.bit_count()==m.bit_count() for g in moves[begin:begin+n])
    traces = tuple(sum(((g>>i)&1)<<t for t,g in enumerate(moves)) for i in range(n))
    return Traffic(tuple(moves),traces,begin,n,1,w,int(held>0))


def chute(hooks,goods,stable,read,stop):
    # Goods cannot wait. Keep the infinite-capacity history for the observer.
    unequal = hooks ^ goods
    low = high = stock = 0
    drop = [-1,-1,-1]
    while unequal:
        event = unequal & -unequal
        stock += 1 if hooks & event else -1
        if stock<low or stock>high:
            for p in range(3):
                if drop[p]<0 and not 0<=stock<=p:
                    drop[p] = event.bit_length()-1
            high,low = max(stock,high),min(stock,low)
        unequal ^= event
    for tick in (stable,read,stop):
        prefix = (1<<tick)-1
        assert (hooks&prefix).bit_count()-(goods&prefix).bit_count()==stock
    assert max(drop)<read
    units = (goods>>read).bit_count()
    assert units>0 and units==(hooks>>read).bit_count()
    return Profile(tuple(drop),units,low,high)


chute = lru_cache(maxsize=65536)(chute)


def fresh():
    return {k:Counter() for k in ("counts","outcomes","timing","goods","space",
                                  "groups","changes","errors")} | {"first":{}}


def enter(book,arm,sig,pop):
    left,right = (chute(sig.hooks,g,sig.stable,sig.read,sig.stop) for g in sig.ports)
    assert left.units==right.units==pop
    names = []
    for p,(a,b) in enumerate(zip(left.fall,right.fall)):
        field = arm+str(p)+"/"
        name = category((a,b))
        book["outcomes"][field+name] += 1
        book["timing"][field+f"{a}/{b}"] += 1
        book["goods"][field+f"{pop if a<0 else 0}/{pop if b<0 else 0}"] += 1
        names.append(name)
    return left,right,names


def measure(n,w):
    book = fresh()
    tally = book["counts"]
    examples = book["first"]
    errors = book["errors"]
    for mask in loads(n):
        pop = mask.bit_count()
        free = lane(n,mask,0,0,0)
        a = lane(n,mask,w,0,0)
        origin = check_cargo(n,mask,a,0)
        # A given second crossing is shared across all admissible pairs of ports.
        second = {}
        for j in range(1,n-3):
            for tau in range(1,n-3):
                b = lane(n,mask,w,j,tau)
                clone = check_cargo(n,mask,b,1)
                assert not (clone[0] & origin[0])
                second[j,tau] = b
        tally["fleet"] += 1
        for u,v in sites(n):
            base = [n,w,mask,u,v]
            lag = v-u
            tally["base"] += 1
            tally["a_held"] += a.waited
            _,_,nothing = enter(book,"clear",observe(n,u,v,free,free,free),pop)
            real,copy,before = enter(book,"a",observe(n,u,v,a,free,free),pop)
            one,two,parallel = enter(book,"parallel",observe(n,u,v,a,a,free),pop)
            book["space"][f"{a.waited}/{real.low}/{real.high}"] += 1
            assert nothing==["both"]*3 and one==two
            if any(name not in ("both","neither") for name in parallel):
                errors["parallel"] += 1
                examples.setdefault("parallel_error",base)
            if real.low<0 or real.high>(w+1)//2:
                errors["capacity"] += 1
                examples.setdefault("capacity_error",[*base,real.low,real.high])
            if real.fall[1]>=0:
                tally["a_overflow"] += 1
                examples.setdefault("overflow",[*base,real.high,real.fall[1]])
            for j in range(1,v-1):
                for tau in range(1,n-3):
                    b = second[j,tau]
                    first,_,_ = enter(book,"b",observe(n,u,v,free,b,free),pop)
                    sig = observe(n,u,v,a,b,free)
                    left,right,after = enter(book,"both",sig,pop)
                    assert first.fall==(-1,-1,-1) and left==real
                    hit = str(a.waited)+str(b.waited)
                    kind = "aligned" if j==tau==lag else "equal" if j==tau else "offset"
                    apart = "apart" if tau>=w else "overlap"
                    on_hook = sig.hooks==sig.ports[1]
                    on_car = sig.ports[0]==sig.ports[1]
                    group = f"{hit}/{kind}/{apart}/{int(on_hook)}/{int(on_car)}"
                    book["groups"][f"{group}/{before[1]}/{after[1]}"] += 1
                    for p in range(3):
                        book["changes"][f"{p}/{before[p]}/{after[p]}"] += 1
                    tally["pairs"] += 1
                    tally[hit] += 1
                    if on_hook:
                        tally["hook"] += 1
                    if on_car:
                        tally["car"] += 1
                    if kind=="aligned":
                        tally["aligned"] += 1
                        if not on_hook:
                            errors["aligned"] += 1
                            examples.setdefault("aligned_error",[*base,j,tau])
                    if after[1]=="replay":
                        assert a.waited and b.waited
                        row = [*base,j,tau,left.high,right.low,right.high,
                               left.fall[1],right.fall[1],0,pop]
                        tags = ["replay","replay_"+kind,"replay_"+apart]
                        if on_hook:
                            tags.append("replay_exact")
                        if apart=="apart":
                            tags.append("apart_"+kind)
                            if on_hook:
                                tags.append("apart_exact")
                            if kind=="offset" and not on_hook:
                                tags.append("apart_inexact_offset")
                        for tag in tags:
                            tally[tag] += 1
                            examples.setdefault(tag,row)
    return book


def main():
    total = fresh()
    for n in range(6,13):
        for w in range(1,5):
            book = measure(n,w)
            emit(dict(n=n,w=w,**book))
            for field in book:
                if field=="first":
                    for k,value in book[field].items():
                        total[field].setdefault(k,value)
                else:
                    total[field].update(book[field])
            chute.cache_clear()
    emit(dict(n="all",w="all",**total))


if __name__ == "__main__":
    main()
