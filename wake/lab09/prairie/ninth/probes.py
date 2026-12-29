"""A probe knows the spatial address, but sees only the outgoing door."""
from math import isqrt
from rooms import run
from timing import spatial
import csv
import sys


def blocks(n):
    p = 1
    while p*(2*p+1)<n:
        p += 1
    h = 2*p+1
    cycle = [((i+1)*p*n)//h-(i*p*n)//h for i in range(h)]
    assert min(cycle)>0 and max(cycle)<=n//2 and sum(cycle)==p*n
    return cycle+[p]+cycle


def interactive(n,ask):
    # Act as if the line were true until it makes a false prediction.
    low,high = 0,n
    while low<high:
        cut = (low+high+1)//2
        j = n+1-cut
        if ask(j):
            low,high = 0,high-cut
        else:
            low,high = low+j,n
    if low and ask(n+1-low)!=1:
        return 1
    for j in (n//2,n//2,1):
        if ask(j):
            return 1
    return 0


def counters(n,d):
    if d:
        return [(z,b) for b in range(2) for z in range(n)]
    return [(a,0) for a in range(n+1)]


def step(n,d,state,j):
    a,b = state
    mid = n//2+1
    if d:
        if j==mid:
            j = j-1+b
            b = 1-b
        elif j>mid:
            j -= 1
    y,x = divmod(a+j,n+1-d)
    return y,(x,b)


def test(n,d,start,real):
    g = spatial(n,d)
    def reset():
        nonlocal state,elapsed
        state = start
        elapsed = 0
    def ask(j):
        nonlocal state,elapsed
        assert 1<=j<=n
        elapsed += 1
        if real:
            y,state,_ = run(g,state,j-1)
        else:
            y,state = step(n,d,state,j)
        return y
    state,elapsed = None,0
    reset()
    word = tuple(ask(j) for j in blocks(n))
    reset()
    result = interactive(n,ask)
    assert result==d,(n,d,start,real,'feedback')
    return word,elapsed


def estimates(n):
    root = isqrt(8*n)
    return root+int(root**2<8*n)-1,n.bit_length()


def trials():
    yield ['n','full_states','tested_line','tested_detached','fixed_lower','fixed_used',
           'adaptive_lower','adaptive_used','line_words','detached_words']
    for n in range(3,130,2):
        for real in range(1+int(n<=13)):
            lang = [set(),set()]
            worst = 0
            sizes = []
            for d in (0,1):
                starts = range(1<<n) if real else counters(n,d)
                sizes.append(len(starts))
                for start in starts:
                    word,elapsed = test(n,d,start,real)
                    lang[d].add(word)
                    worst = max(worst,elapsed)
            assert not lang[0]&lang[1],(n,real,'fixed')
            x,y = estimates(n)
            assert x<=len(blocks(n))<=x+8 and y<=worst<=y+4
            yield [n,real,*sizes,x,len(blocks(n)),y,worst,*map(len,lang)]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(trials())
