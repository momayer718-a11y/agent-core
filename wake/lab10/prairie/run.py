"""Run from this directory. All payoffs in fifths."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from random import Random

RADIX = (3, 3, 4, 2, 2, 2, 2)
def field(r):
    def pulse():
        return r.choice((-1, 1)) if r.randrange(10) else 0
    return [(pulse(), pulse()) for _ in range(64)]

def play(g, scene, a=1, hard=None):
    l, r, out, *bits = g
    score = used = opened = mask = 0
    for i, (x, y) in enumerate(scene):
        s = (0, x, y)
        u, v = s[l], s[r]
        z = 0
        if u and v and used < 48:
            used += 1
            score -= 1
            z = bits[2*(u>0)+(v>0)] if hard is None else hard(x, y)
        if (0, x>0, y>0, z)[out]:
            score += 5*(a*x+y-1)
            opened += 1
            mask |= 1 << i
    return score, used, opened, mask

def code(g):
    if set(g[:2]) != {1, 2} or g[2] != 3:
        return None
    scene = [(x,y) for x in (-1,0,1) for y in (-1,0,1)]
    mask = play(g, scene)[3]
    b = [(mask >> i)&1 for i in (0,2,6,8)]
    if b[:2] == b[2:] or b[::2] == b[1::2]:
        return None
    return sum(v << j for j,v in enumerate(b))

def describe(start, history):
    end = history[-10:]
    funcs = set(code(g) for g,_ in end)
    stable = funcs.pop() if len(funcs)==1 else None
    return dict(g=history[-1][0], stable=stable,
                bypass=all(g[2]!=3 for g,_ in end),
                dead=all(not n for _,n in end),
                static=all(g==start for g,_ in history),
                never_power=all(not n for _,n in history),
                never_wire=all(g[2]!=3 for g,_ in history),
                live_wire=sum(bool(n and g[2]==3) for g,n in history),
                active=sum(code(g)!=None for g,_ in history))

def pack(g):
    return ''.join(map(str,g))

def discovery():
    lines = []
    with open('steps.csv','x') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('seed phase step arm locus delta parent mutant before after take used open retained'.split())
        for seed in range(10100,10132):
            r = Random(seed)
            g = [r.randrange(k) for k in RADIX]
            arms = [g,g]
            record = [[],[]]
            for phase,a in enumerate((1,4,1)):
                starts = arms.copy()
                histories = [[],[]]
                for t in range(60):
                    j = r.randrange(7)
                    d = r.randrange(1,RADIX[j])
                    scene = field(r)
                    for h,p in enumerate(arms):
                        m = p.copy()
                        m[j] = (p[j]+d)%RADIX[j]
                        b,c = play(p,scene,a), play(m,scene,a)
                        take = int(h==1 or c[0]>=b[0])
                        arms[h] = (p,m)[take]
                        _,n,o,_ = (b,c)[take]
                        histories[h].append((arms[h],n))
                        w.writerow([seed,phase,t,h,j,d,pack(p),pack(m),b[0],c[0],take,n,o,pack(arms[h])])
                for h in range(2):
                    record[h].append(describe(starts[h], histories[h]))
            lines.append(record)
    counts = Counter(l[0][0]['stable'] for l in lines)
    counts.pop(None,None)
    winner = min(counts,key=lambda k:(-counts[k],k)) if counts else None
    with open('freeze.json','x') as f:
        json.dump(dict(winner=winner,lines=lines),f,separators=(',',':'))
        f.write('\n')
    print(counts,winner)

if __name__=='__main__' and sys.argv[1:]==['A']:
    discovery()
