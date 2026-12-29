"""Complete two-switch feedback census. Negative destinations mean control switches."""
from itertools import product
from collections import Counter
import csv
import sys

from first import paired,ports


def classify(w):
    seen = {v for v in w[:2] if v<0}
    if len(seen)==1:
        i = next(iter(seen))
        seen.update(v for v in w[2*(i+3):2*(i+4)] if v<0)
    if len(seen)<2:
        return 'unused'
    x,y = w[2:4],w[4:6]
    if x==(-2,-2) or y==(-1,-1) or max(x+y)<0:
        return 'trapped'
    return 'ok'


def controller(w):
    rows = []
    for mask in range(4):
        row = []
        for dest in w[:2]:
            a = mask
            while dest<0:
                i = dest+2
                dest = w[2+2*i+((a>>i)&1)]
                a ^= 1<<i
            row.append((dest,a))
        rows.append(tuple(row))
    return tuple(rows)


def diamond(rows):
    for state in range(4):
        a,u = rows[state][0]
        b,v = rows[state][1]
        c,s = rows[u][1]
        d,t = rows[v][0]
        if s!=t or sorted((a,c))!=sorted((b,d)):
            return False
    return True


def tables():
    raw = [['n','wiring','commutes','known','unknown','equal_forever_known','equal_forever_unknown']]
    summary = [['n','all','unused','trapped','legal','order_sensitive',
                'blind_known','blind_unknown','best_known','best_unknown','example_known','example_unknown']]
    for n in (3,5,7):
        count = Counter()
        best = [None,None]
        memo = {}
        for w in product((-2,-1,*ports(n)),repeat=6):
            kind = classify(w)
            count[kind] += 1
            if kind!='ok':
                continue
            rows = controller(w)
            ok = diamond(rows)
            count['sensitive'] += not ok
            if rows not in memo:
                memo[rows] = paired(n,rows)
            outcome = memo[rows]
            known = outcome[0][0]
            unknown = 'inf' if any(b for _,b in outcome) else max(t for t,b in outcome)
            name = ''.join({-2:'A',-1:'B'}.get(i,str(i)) for i in w)
            raw.append([n,name,int(ok),known,unknown,outcome[0][1],sum(b for t,b in outcome)])
            for j,v in enumerate((known,unknown)):
                if v=='inf':
                    count[j] += 1
                elif best[j] is None or (v,name)<best[j]:
                    best[j] = v,name
        summary.append([n,(n+1)**6,count['unused'],count['trapped'],count['ok'],
                        count['sensitive'],count[0],count[1],*(v for v,w in best),*(w for v,w in best)])
    return raw,summary


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
