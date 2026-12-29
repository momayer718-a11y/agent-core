"""Fixed wires only. Tables are indexed by entry lane and current switch face."""
import csv
from collections import Counter
from functools import lru_cache
import sys
from grid import Tree


def sizes():
    return [*range(5,258,2),*(2**i-1 for i in range(9,17))]


def probe(n):
    M,m = n+1,n//2
    W = M//2+1
    plan = [(m,m)]
    while W>1:
        d = W//2
        plan.append((d,M-d))
        W -= d
    plan.extend([(2,1),(m,m),(m,m)])
    assert all(0<j<M and j!=M//2 for row in plan for j in row)
    return plan


def circuit(n,change):
    rows = probe(n)
    w = len(rows)
    for i in range(2*w):
        pair = (n,1) if not i else (1,n)
        rows.append(pair[::-1] if i<change else pair)
    return rows


def translate(n,short,program):
    return [(x-int(short and x>n//2+1),y-int(short and y>n//2+1)) for x,y in program]


def run(mod,program,a,y=0):
    word = 0
    for row in program:
        a += row[y]
        y = int(a>=mod)
        a -= mod*y
        word = word*2+y
    return word,a


def binary_tree(n):
    p = probe(n)
    size = 1<<(len(p)-2).bit_length()
    bank = Tree(p[1:]+[p[0]]*(size-len(p)+1))
    travels = bank.cycle()
    # Both lanes hit the very same toggle at each depth. The lane is not recoded.
    assert travels[:len(p)-1]==p[1:]
    return size-1,[p[0],*travels[:len(p)-1]]


def census(n):
    switches,route = binary_tree(n)
    w = len(route)
    result = [n,(n+1)*n,w,switches]
    for erased in (None,0,1):
        plan = route if erased is None else [(r[erased],r[erased]) for r in route]
        dist = []
        bad = 0
        for s in (0,1):
            mod = n+1-s
            table = translate(n,s,plan)
            counts = Counter()
            for a in range(mod):
                code,v = run(mod,table,a)
                counts[code] += 1
                bad += int((code%2,v)!=(s,0 if s else n))
            dist.append(counts)
        left,right = dist
        result.extend([sum(k*right[word] for word,k in left.items()),bad])
    return result


def send(flags,y):
    """Follow all pipes until a room is selected. Lanes 2 and 3 are auxiliary."""
    i,lane = 0,y
    P = len(flags)
    for hops in range(1,4*P+3):
        b = flags[i]
        flags[i] ^= 1
        if lane<2:
            if not b:
                return i,lane,hops
            lane += 2
            continue
        if not b:
            lane -= 2
        i += 1
        if i==P:
            i = 0
            lane ^= 2
    raise AssertionError('control hop cap reached')


@lru_cache(None)
def trials(P):
    # Wires leading to the contacts cannot affect the internal routing.
    # Share the resulting instruction and lane traces at equal P.
    layouts = set()
    for indices in (list(range(P)),list(reversed(range(P))),
                    list(range(0,P,2))+list(range(1,P,2))):
        for z in range(P+1):
            layouts.add(tuple(sorted(indices[:z])))
    max_hops = 0
    out = []
    for blank in sorted(layouts):
        for start in (0,1):
            flags = bytearray([1])*P
            for j in blank:
                flags[j] = 0
            physical = []
            expected = []
            for k,i in enumerate((*blank,*range(P))):
                y = start^(k%2)
                j,l,hops = send(flags,y)
                max_hops = max(max_hops,hops)
                physical.append((j,l))
                expected.append((i,y))
            assert flags==bytearray([1])*P
            assert physical==expected
            out.append((physical,expected))
    return out,max_hops


def replay(n,program,s,a,y):
    P = len(program)
    flags = bytearray([1])*P
    obs = ''
    for _ in range(P):
        i,l,hops = send(flags,y)
        pin = program[i][l]
        y,a = divmod(a+pin-(s and pin>n//2+1),n+1-s)
        obs += str(y)
    assert all(flags)
    return obs,a,y


def cycle_row(n,change):
    program = circuit(n,change)
    P = len(program)
    w = P//3
    samples,max_hops = trials(P)
    for actual,abstract in samples:
        assert [program[i][l] for i,l in actual]==[program[i][l] for i,l in abstract]
    row = [n,w,P,change,(n+1)*n*4**P,len(samples),max_hops]
    for s in (0,1):
        mod = n+1-s
        local = translate(n,s,program)
        endings,actions = set(),set()
        lower,upper = P,0
        for a in range(mod):
            code,last = run(mod,local,a)
            endings.add((last,code%2))
            actions.add(code%(1<<(2*w)))
            lower = min(lower,code.bit_count())
            upper = max(upper,code.bit_count())
        assert len(actions)==len(endings)==1
        v,u = endings.pop()
        word,last,y = replay(n,program,s,v,u)
        assert (last,y)==(v,u)
        assert run(mod,local,v,u)==(int(word,2),v)
        action = format(actions.pop(),'0'+str(2*w)+'b')
        assert word[w:]==action
        row.extend([lower,upper,v,action.count('1'),word.count('1'),word])
    return row


def tables():
    data = [['n','vote_pairs','w','switches','live_pairs','live_bad_states',
             'lane0_pairs','lane0_bad_states','lane1_pairs','lane1_bad_states']]
    cycle = [['n','w','P','swap_first','initial_pairs','layout_trials','max_hops',
              *(s+'_'+suffix for s in ('line','short') for suffix in
                ('min','max','end','action_ones','steady_ones','steady_word'))]]
    for n in sizes():
        data.append(census(n))
        if n>=17:
            for change in (0,1,2):
                cycle.append(cycle_row(n,change))
    return data,cycle


if __name__=='__main__':
    for table in tables():
        csv.writer(sys.stdout,lineterminator='\n').writerows(table)
