"""Independent all-wiring check by eliminating the non-entry switches.

Switches 0, 1 and the reader remain as junctions. All other wires are fixed
per block. A bit indexes a choice of six junction wires followed by the tap.
"""
from csv import DictReader
from itertools import product


def need(ok, message):
    if not ok:
        raise ValueError(message)


def wiring_masks(n):
    q = n+2
    count = n*q**6
    universe = (1 << count)-1
    # These positions use the opposite bit ordering from the simulator.
    stride = 1
    choices = []
    for width in [n]+[q]*6:
        span = stride * width
        unit = universe//((1 << span)-1)*((1 << stride)-1)
        choices.insert(0,[unit << (k*stride) for k in range(width)])
        stride = span
    labels = []
    for node in (0,1,n):
        for s in range(1<<n):
            if node<n:
                labels.append(choices[2*node+((s >> (n-1-node)) & 1)])
            else:
                take = sum(choices[-1][i] for i in range(n) if (s >> (n-1-i)) & 1)
                labels.append([a ^ ((a ^ b) & take) for a,b in zip(choices[4],choices[5])])
    return universe,labels


def simplify(n, fixed, labels):
    """Eliminate all consecutive runs through the fixed switches."""
    m = 1<<n
    def jump(u,s):
        past = set()
        while 2<=u<n:
            if (u,s) in past:
                return 4*m  # a cycle without a junction
            past.add((u,s))
            mask = 1 << (n-1-u)
            u = fixed[2*(u-2)+int(bool(s & mask))]
            s ^= mask
        return (u if u<2 else u-n+2)*m + s
    end = [[jump(u,s) for s in range(m)] for u in range(n+2)]
    rows = []
    for k, cases in enumerate(labels):
        node, s = divmod(k,m)
        if node!=2:
            s ^= 1 << (n-1-node)
        combined = {}
        for table,mask in zip(end,cases):
            j = table[s]
            combined[j] = combined.get(j,0) | mask
        rows.append(tuple(combined.items()))
    return rows


def forward(rows, m, seeds, restart):
    """Untagged closure. Restarts may be either letter, or forbidden."""
    marks = [0]*(4*m+1)
    pending = seeds
    while pending:
        after = {}
        for v,bits in pending.items():
            bits &= ~marks[v]
            if not bits:
                continue
            marks[v] |= bits
            if v<3*m:
                for dst,cond in rows[v]:
                    part = bits & cond
                    if part:
                        after[dst] = after.get(dst,0) | part
            elif restart and v<4*m:
                for dst in (v-3*m,v-2*m):
                    after[dst] = after.get(dst,0) | bits
        pending = after
    return marks


def reverse(rows, m, at_exit):
    """Solve by in-place substitution of successor values, starting from false."""
    values = [0]*(3*m)+at_exit+[0]
    dirty = set(range(3*m))
    incoming = [set() for _ in values]
    for i,row in enumerate(rows):
        for j,_ in row:
            incoming[j].add(i)
    while dirty:
        i = dirty.pop()
        new = 0
        for j,cond in rows[i]:
            new |= cond & values[j]
        if new != values[i]:
            values[i] = new
            dirty.update(incoming[i])
    return values


def decide(n, fixed, tables):
    universe, labels = tables
    m = 1 << n
    rows = simplify(n, fixed, labels)
    # E includes the empty word. Z consists of the endpoints of one more zero.
    reached = forward(rows,m,{3*m:universe},True)
    prior = reached[3*m:4*m]
    zero = forward(rows,m,dict(enumerate(prior)),False)[3*m:4*m]
    # An ambiguity is a reachable prior with a one-edge path into Z.
    into_zero = reverse(rows,m,zero)
    collision = 0
    for i in range(m):
        collision |= prior[i] & into_zero[m+i]
    stops = reverse(rows,m,[universe]*m)
    always = universe
    for bits in stops[:2*m]:
        always &= bits
    return collision.bit_count(), always & ~collision


def decode(n, fixed, j):
    d, tap = divmod(j,n)
    free = []
    for _ in range(6):
        d,t = divmod(d,n+2)
        free.insert(0,t)
    need(d==0, 'index overflow')
    return tap,tuple(free[:4])+fixed+tuple(free[4:])


def symmetries(n):
    for flip_input in (0,1):
        for flip_aux in range(1 + (n==4)):
            idx = list(range(n+2))
            if flip_input:
                idx[0],idx[1] = 1,0
            if flip_aux:
                idx[2],idx[3] = 3,2
            yield idx


def transform(fixed,p):
    n = len(p)-2
    return tuple(p[fixed[(p[i]-2)*2+j]] for i in range(2,n) for j in (0,1))


def audit_size(n, verbose=False):
    tables = wiring_masks(n)
    done, winners = set(),set()
    collision = 0
    blocks = 0
    for fixed in product(range(n+2),repeat=2*n-4):
        if fixed in done:
            continue
        equivalents = {transform(fixed,p):p for p in symmetries(n)}
        need(not done.intersection(equivalents), 'overlapping blocks')
        done.update(equivalents)
        clashes,bits = decide(n,fixed,tables)
        collision += len(equivalents)*clashes
        while bits:
            low = bits & -bits
            tap, links = decode(n,fixed,low.bit_length()-1)
            for p in equivalents.values():
                code = ''.join(str(p[links[2*p[i]+j]]) for i in range(n+1) for j in (0,1))
                winners.add((str(n),str(p[tap]),code))
            bits -= low
        blocks += 1
        if verbose and blocks%50==0:
            print('Independent check',n,len(done),'blocks covered.',flush=True)
    need(len(done)==(n+2)**(2*n-4),'missing block')
    tested = len(done)*tables[0].bit_length()
    return (n,tested,collision,tested-collision-len(winners),len(winners)),winners,blocks


def verify(data):
    expected = {(r['n'],r['tap'],r['links']) for r in DictReader(data['retention'])}
    got = set()
    for n in (3,4):
        row,accepted,blocks = audit_size(n,True)
        need(','.join(map(str,row))==data['stages'][n-2], 'second census')
        got.update(accepted)
        print('Independent blocks:',blocks,'derived counts:',row,flush=True)
    need(got==expected and len(got)==len(data['retention'])-1, 'different accepted graphs')


if __name__=='__main__':
    from pathlib import Path
    verify({k:Path(k+'.csv').read_text().splitlines() for k in ('retention','stages')})
