"""Finite buffers at each receiving chute. Both chutes obey the same mechanics."""
from collections import Counter, namedtuple
from functools import lru_cache
from crossing import emit
from freight import JOBS, traffic, loads, sites, observe, category, first

Room = namedtuple("Room","up down double_up double_down units peak floor")
OPTIONS = ("00","10","01","11")


def balances(hooks,goods,stable,read,stop):
    # Run the uncapped balance first. Simultaneous opposing pushes cancel.
    # A physical chute follows it exactly until the first fall.
    diff = hooks ^ goods
    amount = high = low = 0
    times = {-2:-1,-1:-1,1:-1,2:-1}
    while diff:
        bit = diff & -diff
        amount += 1 if bit & hooks else -1
        if amount in times and times[amount]<0:
            times[amount] = bit.bit_length()-1
        high,low = max(high,amount),min(low,amount)
        diff -= bit
    def at(k):
        before = (1<<k)-1
        return (hooks & before).bit_count()-(goods & before).bit_count()
    # A surviving chute has repeated its inventory once the flow repeats.
    assert at(stable)==at(read)==amount
    waiting = max(0,-at(read))
    delivered = waiting+(goods>>read).bit_count()-max(0,-amount)
    assert delivered == (hooks>>read).bit_count() > 0
    return Room(times[1],times[-1],times[2],times[-2],delivered,high,low)


balances = lru_cache(maxsize=32768)(balances)


def fall(room,limits):
    upper = room.up if limits[0]=="0" else room.double_up
    lower = room.down if limits[1]=="0" else room.double_down
    return max(upper,lower) if min(upper,lower)<0 else min(upper,lower)


def measure_room(sig):
    return tuple(balances(sig.hooks,g,sig.stable,sig.read,sig.stop) for g in sig.ports)


def extent(n,mask):
    length = 0
    while length < mask.bit_count() and mask >> ((-2*length)%n) & 1:
        length += 1
    return length


def check_wave(n,mask,lane,fast):
    k = extent(n,mask)
    cars = mask
    violations = 0
    for t,g in enumerate(lane.departures):
        expected = 1<<((-t)%n) if t<k else 0
        if (cars ^ g) != expected:
            violations += 1
        cars = (cars^g) | ((g<<1)&((1<<n)-1)) | (g>>(n-1))
    for t,g in enumerate(fast.departures):
        if mask.bit_count()-g.bit_count()!=int(k>0 and t==0):
            violations += 1
    return k,violations


def add(entry,key,peak,rule,k):
    counts,earliest,fall_times,receipts = entry
    n,mask,u,v = key
    a,b = (fall(data,rule) for data in peak)
    loads_a = peak[0].units if a<0 else 0
    loads_b = peak[1].units if b<0 else 0
    assert loads_a == (mask.bit_count() if a<0 else 0)
    assert loads_b == (mask.bit_count() if b<0 else 0)
    name = category((a,b))
    tags = ["all",name]
    if k:
        tags.append("wait_"+name)
    if a>=0 and b>a:
        tags.append("temporary_copy")
    if name=="correct":
        tags.append("early" if b<v else "later")
    if a>=0 and a<v:
        tags.append("true_early")
    if b>=0 and b<v:
        tags.append("copy_early")
    witness = [*key,k,a,b,loads_a,loads_b]
    for s in tags:
        counts[s] += 1
        earliest.setdefault(s,witness)
    fall_times[f"{a}/{b}"] += 1
    receipts[f"{loads_a}/{loads_b}"] += 1
    return a,b


def fresh():
    return {mode+rule:[Counter(),{},Counter(),Counter()]
            for mode in ("carry","follow") for rule in OPTIONS}


def measure(n):
    book = fresh()
    test = Counter()
    first_case = {}
    for mask in loads(n):
        a,b,f = (traffic(n,mask,JOBS[s]) for s in ("carry","away","follow"))
        k,bad = check_wave(n,mask,a,f)
        test["wave_errors"] += bad
        if bad:
            first_case.setdefault("wave_error",[n,mask])
        test["fleet"] += 1
        test["cost"] += sum(mask.bit_count()-g.bit_count() for g in a.departures)
        for u,v in sites(n):
            key = n,mask,u,v
            d,h = n-v,n-u
            test["pairs"] += 1
            if k:
                test["wait"] += 1
                test["at_u" if k>h else "only_v" if k>d else "before_v"] += 1
            for mode,lane in (("carry",a),("follow",f)):
                sig = observe(n,u,v,lane,b,b)
                peak = measure_room(sig)
                assert peak == measure_room(sig._replace(ports=sig.ports[::-1]))[::-1]
                timing = []
                for rule in OPTIONS:
                    timing.append(add(book[mode+rule],key,peak,rule,k))
                if mode=="follow":
                    continue
                if len(set(map(category,timing)))==4:
                    test["four"] += 1
                    first_case.setdefault("four",list(key))
                    if timing[1][1]<v:
                        first_case.setdefault("four_early",list(key))
                predicted = (d if k>d else -1,h+(v-u) if k>h else v if k else -1)
                if predicted != timing[0]:
                    test["clock_error"] += 1
                    first_case.setdefault("clock_error",[*key,*predicted,*timing[0]])
                if not (0<=peak[0].floor<=peak[0].peak<=1 and
                        -1<=peak[1].floor<=peak[1].peak<=0):
                    test["balance_error"] += 1
                    first_case.setdefault("balance_error",list(key))
    return dict(size=n,book=book,test=test,witness=first_case)


def main():
    book = fresh()
    test,witness = Counter(),{}
    for n in range(6,17):
        data = measure(n)
        emit(data)
        for k,fields in data["book"].items():
            for i in (0,2,3):
                book[k][i].update(fields[i])
            for name,example in fields[1].items():
                book[k][1].setdefault(name,example)
        test.update(data["test"])
        for key,value in data["witness"].items():
            witness.setdefault(key,value)
        balances.cache_clear()
    emit(dict(size="all",book=book,test=test,witness=witness))


if __name__ == "__main__":
    main()
