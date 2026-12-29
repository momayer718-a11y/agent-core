"""Observe the same port with and without traversal time."""
from collections import Counter
from fractions import Fraction
import csv
import sys

from rooms import run


def spatial(n,d):
    m = n//2
    g = [(i-1 if i else n,i+1 if i<n-1 else n+1) for i in range(n)]
    if d:
        g[m-1] = g[m-1][0],m+1
        g[m+1] = m-1,g[m+1][1]
    return g


def backbone(n,d,x):
    m = n//2
    return (x%(1<<m) | ((x>>(m+1))<<m)) if d else x


def histories(n,d):
    g = spatial(n,d)
    traces = []
    bad = [0]*4
    for start in range(1<<n):
        x = start
        path = []
        for j in range(4):
            y,x,t = run(g,x,n//2)
            path.append((y,t))
            z = backbone(n,d,x)
            bad[j] += int(z&(z+1)!=0)
            if j==1:
                assert z.bit_count()==backbone(n,d,start).bit_count()
                assert not d or not ((x^start)>>(n//2)&1)
        traces.append(tuple(path))
    return traces,bad


def study():
    data = [['n','timed','pulses','all_pairs','matching_pairs','accuracy',
             'example_line','example_detached','shared_example']]
    order = [['n','detached','states','unsorted_1','unsorted_2','unsorted_3','unsorted_4']]
    for n in range(3,14,2):
        worlds = []
        for d in range(2):
            paths,bad = histories(n,d)
            worlds.append(paths)
            order.append([n,d,1<<n,*bad])
        for timed in (0,1):
            for t in range(5):
                a,b = ([seq[:t] if timed else tuple(y for y,h in seq[:t]) for seq in w]
                       for w in worlds)
                l,r = Counter(a),Counter(b)
                overlaps = l&r
                matches = sum(l[v]*r[v] for v in overlaps)
                score = 1-Fraction(sum(overlaps.values()),2<<n)
                if matches:
                    key = min(overlaps)
                    name = ' '.join(f'{y}/{h}' for y,h in key) if timed else ''.join(map(str,key))
                    sample = [a.index(key),b.index(key),name]
                else:
                    sample = ['','','']
                data.append([n,timed,t,4**n,matches,score,*sample])
    return data,order


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(study()[int(sys.argv[1])])
