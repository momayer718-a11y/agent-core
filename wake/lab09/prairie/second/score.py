"""Bit k represents the k-th double deletion in lexicographic order."""
from gas import combinations, encode, walk
import json

def points(h):
    n = int(h,16)
    return [i for i in range(256) if n>>i&1]

def distance(a,b):
    return max(min(d,16-d) for d in (abs(a//16-b//16),abs(a%16-b%16)))

def matrix(p,y,n):
    t = (p&y).bit_count()
    f = p.bit_count()-t
    return [t,f,y.bit_count()-t,n-f-y.bit_count()]

def score(r):
    base = points(r['history'][8])
    frames = list(walk(base,6))[2::2]
    pos = [{v:k for k,v in s.items()} for s in frames]
    deps = [{i:{a for a,h in zip(base,r['singles']) if not int(h[t],16)>>s[i]&1}
             for i in base} for t,s in enumerate(pos)]
    d = deps[-1]
    pairs = list(combinations(base,2))
    n = len(pairs)
    touch = {i:sum(1<<k for k,p in enumerate(pairs) if i in p) for i in base}
    def hit(group):
        bits = 0
        for i in group:
            bits |= touch[i]
        return bits
    table = hit([a for a in base if 2*sum(a in d[i] for i in base)>=len(base)])
    final = pos[-1]
    outcomes = [int(x,16) for x in r['doubles']]
    masks = {}
    for i,j in final.items():
        near = min(base,key=lambda a:(distance(a,j),a))
        y = sum(1<<k for k,x in enumerate(outcomes) if not x>>j&1)
        masks[i] = [y,hit(d[i]),touch[i],0,touch[near],table]
    far = [(i,j) for i,j in pairs if distance(final[i],final[j])>=5]
    def tally(groups):
        totals = [[0]*4 for _ in range(5)]
        for y,*pred in groups:
            for row,p in zip(totals,pred):
                for k,v in enumerate(matrix(p,y,n)):
                    row[k] += v
        return totals
    single = tally(masks.values())
    joint = tally(([a&b for a,b in zip(masks[i],masks[j])] for i,j in far))
    # E = either empty, D = disjoint, I = intersecting
    paths = {}
    partial = 0
    rates = [[0,0],[0,0]]
    examples = {}
    for i,j in far:
        path = ''.join('E' if not s[i] or not s[j] else 'I' if s[i]&s[j] else 'D' for s in deps)
        paths[path] = paths.get(path,0)+1
        a,b = d[i],d[j]
        if not (a&b and a-b and b-a):
            continue
        partial += 1
        y = masks[i][0]&masks[j][0]
        for k,m in enumerate((hit(a&b)&hit(set(base)-(a|b)),
                              hit(a-b)&hit(b-a))):
            rates[k][0] += (m&y).bit_count()
            rates[k][1] += m.bit_count()
            if not k:
                for label,z in [('miss',m&~y),('hit',m&y)]:
                    if z and label not in examples:
                        idx = (z&-z).bit_length()-1
                        examples[label] = [final[i],final[j],sorted(a),sorted(b),pairs[idx],idx]
    return dict(seed=r['seed'],size=len(base),sizes=[len(d[i]) for i in base],
                far=len(far),partial=partial,paths=paths,rates=rates,
                single=single,joint=joint,examples=examples)

if __name__ == '__main__':
    for line in open('states.jsonl'):
        print(encode(score(json.loads(line))),end='')
