"""Explore effects in order of minimum word length on each panel."""
from collections import Counter
from itertools import product
from math import factorial

from panel import connected, digits, edges, orbit, row, transport, word_string


def representatives(n):
    pairs = n*(n-1)//2
    seen = set()
    for letters in product('FR',repeat=pairs):
        code = ''.join(letters)
        if code in seen:
            continue
        family,autos = orbit(n,code)
        seen.update(family)
        yield code,len(family),autos
    if len(seen)!=2**pairs:
        raise ValueError('orientation coverage')
    code = 'B'*pairs
    yield code,1,orbit(n,code)[1]


def search(n,buttons):
    moves = [(bytes([a]),bytes([b])) for a,b in buttons]
    start = bytes(range(n))
    trace = {start:(0,None,None)}
    queue = [start]
    for f in queue:
        d = trace[f][0]+1
        for k,(src,dst) in enumerate(moves):
            g = f.replace(src,dst)
            if g not in trace:
                trace[g] = (d,f,k)
                queue.append(g)
    return trace


def restore(trace,effect,buttons):
    word = []
    while trace[effect][0]:
        _,effect,k = trace[effect]
        word.append(buttons[k])
    return word[::-1]


def inspect(n,code,multiplicity,autos):
    buttons = edges(n,code)
    trace = search(n,buttons)
    maximum = n**n-factorial(n)+1
    if len(trace)>maximum:
        raise ValueError('impossible size')
    counts = Counter()
    found = {}
    for f,(length,_,_) in trace.items():
        conflict = None
        for p in autos[1:]:
            if any(f[p[i]]!=p[f[i]] for i in range(n)):
                conflict = p
                break
        ok = int(conflict is None)
        counts[length,len(set(f)),ok] += 1
        if length:
            key = 'ambiguous' if not ok else 'button' if length==1 else 'compound'
            if key not in found:
                word = restore(trace,f,buttons)
                if ok:
                    alternative = ('','','')
                else:
                    other = transport(f,conflict)
                    start = next(i for i in range(n) if f[i]!=other[i])
                    alternative = (digits(conflict),digits(other),start)
                found[key] = row(n,code,key,length,word_string(word),digits(f),*alternative)
    portable = sum(v for (d,r,k),v in counts.items() if k)
    named = counts.get((1,n-1,1),0)
    summary = row(n,code,multiplicity,len(autos),int(connected(n,buttons)),
                  len(buttons),named,len(trace),portable,int(len(trace)==maximum),
                  int(portable==maximum),max(d for d,r,k in counts),
                  max(d for d,r,k in counts if k))
    histogram = [row(n,code,*key,counts[key]) for key in sorted(counts)]
    return summary,histogram,[found[k] for k in sorted(found)]


def experiment(verbose=False):
    stats = ['n,code,labeled,automorphisms,strong,buttons,portable_buttons,local,portable,complete,full,max_length,max_portable']
    depths = ['n,code,length,rank,portable,count']
    examples = ['n,code,kind,length,word,effect,alternative_map,other_effect,disputed_start']
    for n in range(3,7):
        start = len(stats)
        for code,size,autos in representatives(n):
            summary,histogram,words = inspect(n,code,size,autos)
            stats.append(summary)
            depths.extend(histogram)
            examples.extend(words)
        if verbose:
            print('Panels',n,len(stats)-start,flush=True)
    return {'panels':stats,'lengths':depths,'examples':examples}


if __name__=='__main__':
    print(*experiment()['panels'],sep='\n')
