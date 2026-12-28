"""Exact integer diffusion. Cell numbers are row-major."""
import csv
import signal
from collections import defaultdict


def edges(h, w):
    for i in range(h*w):
        if i % w < w-1:
            yield i, i+1
        if i // w < h-1:
            yield i, i+w


def trace(h, w, cuts, steps, port=0, hole=None):
    links = list(set(edges(h,w)) - set(cuts))
    heat = [0]*(h*w)
    heat[port] = 1
    out = []
    for _ in range(steps):
        nxt = [4*x for x in heat]
        for i,j in links:
            diff = heat[i]-heat[j]
            nxt[i] -= diff
            nxt[j] += diff
        if hole is not None:
            nxt[hole] -= heat[hole]
        heat = nxt
        out.append(heat[port])
    return tuple(out)


def first():
    signal.alarm(300)
    with open('first.csv','w') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['height','width','u','v','onset','leader','size','one_orbit','trace'])
        for h,w in [(1,43),(7,7)]:
            base = trace(h,w,[],32)
            groups, times = defaultdict(list), defaultdict(list)
            def orbit(e):
                if h==1:
                    return e
                return min(e,tuple(x%w*w+x//w for x in e))
            for e in edges(h,w):
                key = trace(h,w,[e],32)
                t = next((i for i,(x,y) in enumerate(zip(base,key),1) if x!=y),0)
                times[t].append(e)
                groups[key].append(e)
            count = 0
            for key,es in groups.items():
                pure = len(set(map(orbit,es)))==1
                count += pure*len(es)
                for e in es:
                    t = next(i for i,a in times.items() if e in a)
                    writer.writerow([h,w,*e,t,'%d-%d'%es[0],len(es),int(pure),' '.join(map(str,key))])
            print(h,w,len(groups),sum(len(a)==1 for a in times.values()),
                  sum(len(a)==1 for a in groups.values()),count)
            print(max(times.values(),key=len),max(groups.values(),key=len))
    signal.alarm(0)


if __name__ == '__main__':
    first()
