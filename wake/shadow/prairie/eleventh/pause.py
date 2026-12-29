"""One bank at a time. Exhaustive subsets, including empty and full."""
from collections import Counter
from itertools import product
from signals import analyze, digits, graph, word


def variants(n):
    return product('SR',('coin','fixed'),product((0,1),repeat=n))


def edges(n, side, kind, mask):
    def choices(x,y):
        if not mask[x if side=='S' else y]:
            return [(1,1)]
        skip = (0,1) if side=='S' else (1,0)
        return [(1,1),skip] if kind=='coin' else [skip]
    return graph(n,choices)


def experiment(verbose=False):
    head = 'n,bank,mode,mask'
    totals = [head+',G,A,P,W,N,reachable,almost_sure,max_finite']
    hist = [head+',class,distance,count,first']
    for n in range(2,5):
        for side,kind,mask in variants(n):
            rows,targets = edges(n,side,kind,mask)
            types,d = analyze(n,rows,targets)
            del rows
            counts = Counter(types)
            key = n,side,kind,word(mask)
            possible = len(d)-counts['N']
            prob = possible-counts['W']
            results = (*key,*(counts[c] for c in 'GAPWN'),possible,prob,max(d))
            totals.append(','.join(map(str,results)))
            histogram = Counter(zip(types,d))
            samples = {}
            for i,pair in enumerate(zip(types,d)):
                if pair not in samples:
                    samples[pair] = word(digits(n,i))
            for pair in sorted(histogram):
                record = (*key,*pair,histogram[pair],samples[pair])
                hist.append(','.join(map(str,record)))
            if verbose:
                print(*key,prob,possible,max(d),flush=True)
    return {'pauses':totals,'paths':hist}


if __name__=='__main__':
    from pathlib import Path
    for stem,lines in experiment(True).items():
        Path(stem+'.csv').write_text('\n'.join(lines)+'\n')
