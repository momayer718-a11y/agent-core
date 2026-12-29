"""Two-way exchange after long quiet operation, for every surviving one-bit contrast."""
import sys
from collections import Counter
from world import read, emit, fault
from mirror import start, drifts, pivot

FIELDS = ('batch life ring seed target phase tile wait_control wait_exposed residue '
          'first_again second_again offpath_at writes_before_repeat')


def key(r):
    return tuple(int(r[k]) for k in ('batch','life','ring'))


def swap(a,b,mask):
    def graft(s,d):
        return (*s[:3], (s[3] & ~mask) | (d[3] & mask))
    return graft(a,b),graft(b,a)


def run():
    index = {key(r):r for r in read('panel.csv')}
    for v in read('control.csv'):
        life, target, normal, visited = start(index[key(v)])
        j = int(v['phase'])
        base = normal[j:]+normal[:j]
        tile = int(v['tile'])
        assert tile not in visited
        bit = 1 << tile
        f = pivot(bit)
        a = base[0]
        first = fault(a,life,target,f)
        outcome, front, ring = first
        m = len(base)
        shift,b = drifts(base,ring,front)
        assert shift == int(v['shift'])
        t = 1+len(front)+ring.index(b)+1024*m
        assert (t+shift)%m == 0 and b[:3]==a[:3]
        second = fault(b,life,target,f)
        assert outcome[-1]==int(v['first_stable']) and second[0][-1]==int(v['next_stable'])
        altered, reversed_ = swap(a,b,bit)
        assert (altered, reversed_) == (b,a)
        assert fault(altered,life,target,f)==second
        assert fault(reversed_,life,target,f)==first
        u,w=a,b
        for s in base:
            assert u==s and u[:3]==w[:3] and u[3]^w[3]==bit
            u,w = f(u,life)[0], f(w,life)[0]
        assert (u,w)==(a,b)
        pre1,pre2=a,b
        for step in range(1+len(front)):
            assert pre1[:3]==pre2[:3]
            x = target if not step else -1
            u = f(pre1,life,skip=x)[0]
            w = f(pre2,life,skip=x)[0]
            if u[:3]!=w[:3]:
                assert pre1[1]//4==tile
                break
            pre1,pre2=u,w
        else:
            raise AssertionError(v)
        assert step>outcome[1] and second[0][1]==outcome[1]
        yield (*key(v), v['seed'], target, j, tile, t+shift, t, shift,
               outcome[-1], second[0][-1], step, v['touches'])


if __name__=='__main__':
    data=list(run())
    emit('counter.csv',FIELDS,data,sys.argv[1:]==['--write'])
    print('Aligned, same time:',Counter(r[9]==0 for r in data))
    for together in [True,False]:
        print(next(r for r in data if (r[9]==0)==together and 0<r[11]<r[10]))
