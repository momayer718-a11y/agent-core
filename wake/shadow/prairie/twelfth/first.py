"""Simultaneous reachability of the 64 deterministic response tables."""
from collections import Counter
from itertools import product

RULES = tuple(format(i,'06b') for i in range(64))
ALL = (1<<64)-1
ONES = [sum(1<<i for i,s in enumerate(RULES) if s[k]=='1') for k in range(6)]


def build(n):
    """Tables are packed in bits. The low state bit is the internal memory."""
    size = 2*n**(2*n)
    digits = [2*n**i for i in reversed(range(2*n))]
    parents = [[] for _ in range(size)]
    goal = []
    for index,v in enumerate(product(range(n),repeat=2*n)):
        s,r = v[:n],v[n:]
        if all(r[y]==x for x,y in enumerate(s)):
            goal.extend([2*index,2*index+1])
        for x,y in enumerate(s):
            correct = r[y]==x
            ds = digits[x]*(1-n if y==n-1 else 1)
            dr = digits[n+y]*(1-n if r[y]==n-1 else 1)
            for b in (0,1):
                i = 2*index+b
                if x:
                    if not correct:
                        parents[i+ds+dr].append((i,ALL))
                elif correct:
                    flip = ONES[b] if not b else ALL^ONES[b]
                    parents[i^1].append((i,flip))
                else:
                    for nxt,advance in product((0,1),repeat=2):
                        e,a = ONES[b+2],ONES[b+4]
                        allowed = (e if nxt else ALL^e) & (a if advance else ALL^a)
                        parents[2*index+dr+ds*advance+nxt].append((i,allowed))
    return parents,goal


def propagate(parents,front,levels=None):
    visited = [0]*len(parents)
    d = 0
    while front:
        later = {}
        for k,bits in front.items():
            bits &= ~visited[k]
            if not bits:
                continue
            visited[k] |= bits
            if levels is not None:
                levels[k].append((bits,d))
            for j,mask in parents[k]:
                part = bits & mask & ~visited[j]
                if part:
                    later[j] = later.get(j,0) | part
        front = later
        d += 1
    return visited


def label(n,i):
    i,b = divmod(i,2)
    result = str(b)
    for _ in range(2*n):
        i,y = divmod(i,n)
        result = str(y)+result
    return result


def solve(n):
    parents,goal = build(n)
    levels = [[] for _ in parents]
    paths = propagate(parents,dict.fromkeys(goal,ALL),levels)
    risk = propagate(parents,{i:ALL^mask for i,mask in enumerate(paths) if mask!=ALL})
    counts = [Counter() for _ in RULES]
    first = [{} for _ in RULES]
    for i,row in enumerate(levels):
        if paths[i]!=ALL:
            row.append((paths[i]^ALL,-1))
        for bits,d in row:
            blocks = [(bits,'G' if d==0 else 'N')] if d<=0 else [
                (bits & ~risk[i],'P'),(bits & risk[i],'M')]
            for part,code in blocks:
                key = (code,d)
                while part:
                    lsb = part & -part
                    rule = lsb.bit_length()-1
                    counts[rule][key] += 1
                    first[rule].setdefault(key,i)
                    part -= lsb
    return counts,first


def experiment(verbose=False):
    summary = ['n,cea,states,solved,reachable,almost_sure,mixed,impossible,max_finite']
    histogram = ['n,cea,class,steps,count,first']
    for n in (2,3,4):
        counts,examples = solve(n)
        winners = []
        for rule,freq,witness in zip(RULES,counts,examples):
            totals = Counter()
            for (code,d),value in sorted(freq.items()):
                totals[code] += value
                case = label(n,witness[code,d])
                histogram.append(f'{n},{rule},{code},{d},{value},{case}')
            size = sum(totals.values())
            if size!=2*n**(2*n):
                raise ValueError('denominator')
            paths = size-totals['N']
            prob = totals['G']+totals['P']
            row = (n,rule,size,totals['G'],paths,prob,totals['M'],totals['N'],
                   max(d for _,d in freq))
            summary.append(','.join(map(str,row)))
            if size==prob:
                winners.append(rule)
        if verbose:
            print(n,len(winners),winners,flush=True)
    return {'first':summary,'distance':histogram}


if __name__=='__main__':
    from pathlib import Path
    for stem,lines in experiment(True).items():
        Path(stem+'.csv').write_text('\n'.join(lines)+'\n')
