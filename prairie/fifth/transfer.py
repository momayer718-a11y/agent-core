"""Challenge the proposed distance rule. Earliest differences are one-based, 0 means none."""
from random import Random
from collections import Counter
from contact import demand, move, rotate, geometry, table, emit


def clearance(n, mask):
    # Expand the blocked-at-start seeds one site right at each tick.
    row = (1 << n) - 1
    future = []
    for _ in range(4*n):
        future.append(row ^ mask)
        mask |= rotate(mask, n, 1)
    return future


def safe(n, mask):
    bits = f'{mask:0{n}b}'[::-1]
    return all(word not in bits+bits for word in ('111', '0011'))


def irregular():
    for ix in range(1024):
        n = (11, 16, 23, 32)[ix//256]
        seed = 83000 + ix
        rng = Random(seed)
        c = rng.randrange(n)
        dist = [0 if i == c else n-rng.randrange(1,n) for i in range(n)]
        timeline = clearance(n, 1<<c)
        for eastbound in (0, 1):
            south = sum(1 << ((n-d)*n+i) for i,d in enumerate(dist) if i != c)
            east = lights = diff = 0
            if eastbound:
                east = 1<<c
            else:
                south |= 1<<c
            enter = [0 if d == 0 else -1 for d in dist]
            absent = ((1<<n)-1) ^ (1<<c)
            for t, expected in enumerate(timeline,1):
                gate = demand(n, lights) & ~(east|south)
                if gate != expected and diff == 0:
                    diff = t
                lights ^= gate
                east, south, _ = move(n, east, south, gate)
                hits = south & absent
                absent ^= hits
                while hits:
                    flag = hits & -hits
                    enter[flag.bit_length()-1] = t
                    hits ^= flag
            predicted = [max(d, (i-c)%n+1+eastbound) if i != c else 0
                         for i,d in enumerate(dist)]
            err = sum(x!=y for x,y in zip(enter,predicted))
            yield seed,n,c,eastbound,diff,err,' '.join(map(str, dist)),' '.join(map(str, enter))


def extreme(n, mask, schedule, full):
    # Full columns cannot move. Empty columns have no vehicles.
    lamps = 0
    for t, expected in enumerate(schedule,1):
        active = demand(n,lamps) & ~(mask if full or t==1 else 0)
        if active != expected:
            return t
        lamps ^= active
    return 0


def masks():
    for n in range(5,16):
        row, _, _, _, offset = geometry(n)
        for mask in range(row+1):
            calendar = clearance(n,mask)
            single = extreme(n,mask,calendar,False)
            full = extreme(n,mask,calendar,True)
            south = mask | ((row ^ mask)<<offset)
            waiting = row ^ mask
            predicted = waiting
            lamps = mismatch = late = 0
            for t, expected in enumerate(calendar,1):
                blocked = demand(n,lamps) & ~south
                if blocked != expected and mismatch == 0:
                    mismatch = t
                lamps ^= blocked
                _,south,_ = move(n,0,south,blocked)
                arrived = south & waiting
                expected_arrivals = predicted & ~expected
                if arrived != expected_arrivals and late == 0:
                    late = t
                waiting ^= arrived
                predicted ^= expected_arrivals
            yield n,mask,int(safe(n,mask)),single,full,mismatch,late


def mixed():
    for ix in range(2048):
        n = (15,16,23,24)[ix//512]
        density = (36,42,48,54)[ix//128 % 4]
        seed = 85000 + ix
        k = round(n*n*(density/100)/2)
        s = Random(seed).sample(range(n*n),2*k)
        east = e1 = e2 = sum(1<<i for i in s[:k])
        south = s1 = s2 = sum(1<<i for i in s[k:])
        mask = (east|south) & ((1<<n)-1)
        lamps = passive = dg = dv = dp = 0
        for t,expected in enumerate(clearance(n,mask),1):
            gate = demand(n,lamps) & ~(east|south)
            second = demand(n,passive) & ~(e2|s2)
            lamps ^= gate
            passive ^= second
            east, south, _ = move(n, east, south, gate)
            e1, s1, _ = move(n, e1, s1, expected)
            e2, s2, _ = move(n, e2, s2, 0)
            if gate != expected and dg == 0:
                dg = t
            if (east,south) != (e1,s1) and dv == 0:
                dv = t
            if second != expected and dp == 0:
                dp = t
        yield seed,n,density,mask,int(safe(n,mask)),dg,dv,dp


if __name__ == '__main__':
    irregular_rows = list(irregular())
    emit('transfer.csv',table('seed n lead east diff err distances first',irregular_rows))
    print('irregular',Counter((r[3],bool(r[4]),bool(r[5])) for r in irregular_rows))
    census = list(masks())
    emit('screen.csv',table('n mask safe isolated full lane arrival',census))
    print('census', Counter((s,bool(a),bool(b),bool(c),bool(d)) for n,m,s,a,b,c,d in census))
    random_rows = list(mixed())
    emit('counter.csv',table('seed n density mask safe both_gate both_car one_way',random_rows))
    print('mixed',Counter((s,bool(a),bool(b),bool(c)) for seed,n,d,m,s,a,b,c in random_rows))
