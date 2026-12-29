"""Reconstruct passage times from sums over initial arrows without simulating hops."""
from collections import Counter
from fractions import Fraction
from audit import read


def first_exit(x,p):
    # Position p is one-based. Decompose the last-exit pattern.
    length = len(x)
    y,r = divmod(sum(x)+p,length+1)
    if y:
        z = list(x)
        for i in range(length-1,-1,-1):
            if sum(z)==r and i<p-1:
                break
            z[i] = 0
    else:
        z = [1-v for v in first_exit(tuple(1-v for v in x[::-1]),length+1-p)[1][::-1]]
    assert sum(z)==r
    duration = (y*(length+1))**2-p*p+2*sum(i*(b-a) for i,(a,b) in enumerate(zip(x,z),1))
    return y,z,duration


def observed(n,d,start):
    mid = n//2
    x = [(start>>i)&1 for i in range(n)]
    if d:
        b = x.pop(mid)
    for i in range(4):
        p = mid+b if d else mid+1
        y,x,h = first_exit(x,p)
        if d:
            b = 1-b
        yield (y,d+h),int(x!=sorted(x,reverse=True))


def audit_clock():
    timings = read('timing.csv')
    ordering = read('order.csv')
    for n in range(3,14,2):
        records = []
        for d in (0,1):
            traces = [list(observed(n,d,x)) for x in range(1<<n)]
            bad = [sum(z for _,z in step) for step in zip(*traces)]
            assert [n,d,1<<n,*bad]==list(map(int,ordering.pop(0)))
            records.append([tuple(y for y,z in path) for path in traces])
        for timed in range(2):
            for t in range(5):
                row = timings.pop(0)
                assert list(map(int,row[:4]))==[n,timed,t,4**n]
                views = [[w[:t] if timed else tuple(y for y,h in w[:t]) for w in side] for side in records]
                a,b = map(Counter,views)
                assert int(row[4])==sum(a[w]*b[w] for w in a)
                assert (int(row[4])==0)==(timed==1 and t>=3)
                assert Fraction(row[5])==Fraction(sum((a|b).values()),2<<n)
                if row[6]:
                    w = views[0][int(row[6])]
                    assert w==views[1][int(row[7])]
                    assert row[8]==(' '.join(f'{y}/{h}' for y,h in w) if timed else ''.join(map(str,w)))
    assert not timings and not ordering
    print('Last-exit sums and paired clock records passed')


if __name__=='__main__':
    audit_clock()
