"""Independent matrix update, simple-path enumeration and holdout checks."""
import json
from pathlib import Path
from random import Random
from collections import Counter

root = Path(__file__).resolve().parent
V = range(12)


def states(seed, label, bits, edges, n=4):
    r = Random(seed*100+label)
    x = list(map(int,bits))
    m = [[0]*12 for _ in V]
    for a,b in edges:
        m[a][b]=m[b][a]=1
    out = []
    for _ in range(n):
        x = [int(2*sum(a*b for a,b in zip(row,x))+x[i]>sum(row))
             for i,row in enumerate(m)]
        i,u,v = r.randrange(12),r.random(),r.random()
        drop = [j for j in V if m[i][j] and x[j]!=x[i]]
        add = [j for j in V if i!=j and not m[i][j] and x[j]==x[i]
               and any(a and b for a,b in zip(m[i],m[j]))]
        if drop and add:
            p,q = drop[int(len(drop)*u)],add[int(len(add)*v)]
            m[p][i]=m[i][p]=0
            m[q][i]=m[i][q]=1
        out.append([''.join(map(str,x)),[[a,b] for a in V for b in V if a<b and m[a][b]]])
    return out


def paths(edges,a,b,area,seen):
    if a==b:
        yield []
        return
    for k,e in enumerate(edges):
        if a in e and (j:=sum(e)-a) in area and j not in seen:
            for rest in paths(edges,j,b,area,seen|{j}):
                yield [k]+rest


def check(r,h):
    seed = r['seed']
    assert seed==h['seed']
    assert states(seed,0,*r['history'][0],8)==r['history'][1:]
    x,E = r['history'][-1]
    targets = r['targets']
    for a,b,y,R,F,B in targets:
        for area,m in [(r['areas'][a],R),(V,F)]:
            p = list(paths(E,a,b,area,{a}))
            if not p:
                assert not m
                continue
            z = min(p,key=len)
            assert [k for k in z[::-1] if all(k in q for q in p if len(q)==len(z))]==m
            if area==V:
                assert set(B)==set.intersection(*map(set,p))
    counts = Counter()
    for label in (3,4):
        results = {(a,b):z for s,a,b,z in h['rows'] if s==label}
        for k in range(-1,len(E)):
            e = [pair for l,pair in enumerate(E) if l!=k]
            base = states(seed,label,x,e)
            for a,b,y,R,F,B in targets:
                flipped = x[:a]+str(1-int(x[a]))+x[a+1:]
                alt = states(seed,label,flipped,e)
                obs = ''.join('01'[u[0][b]!=v[0][b]] for u,v in zip(base,alt))
                assert obs==results[a,b][k+1]
                if results[a,b][0]!=y:
                    continue
                if k==-1:
                    counts['direct' if [a,b] in E or [b,a] in E else 'indirect']+=1
                    counts['mask_disagreement']+=int(set(R)!=set(F))
                    continue
                if obs!=y and k not in R:
                    counts[['outside','cross','inside'][len(set(E[k])&set(r['areas'][a]))]]+=1
                for name,M in zip(['area','full','bridge','lookup','never'],[R,F,B,r['lookup'],[]]):
                    for mode,truth in [('all',obs!=y),('last',obs[-1]!=y[-1])]:
                        term = ('TP' if truth else 'FP') if k in M else ('FN' if truth else 'TN')
                        counts[mode+'_'+name+'_'+term]+=1
    for k,v in counts.items():
        if '_' in k and k!='mask_disagreement':
            assert h['counts'].get(k,0)==v
    return counts


if __name__=='__main__':
    c = Counter()
    with (root/'predictions.jsonl').open() as pred, (root/'holdout.jsonl').open() as hold:
        for seed,r,h in zip(range(9001,9065),map(json.loads,pred),map(json.loads,hold),strict=True):
            assert seed==r['seed']
            c.update(check(r,h))
    print('PASS',dict(c))
