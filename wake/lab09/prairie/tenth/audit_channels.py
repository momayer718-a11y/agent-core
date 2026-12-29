"""An interval calculation and an explicit walk on the original room maps."""
from pathlib import Path
from functools import lru_cache
import csv
import sys


def rows(name):
    with Path(__file__).with_name(name+'.csv').open() as f:
        return list(csv.DictReader(f))


def program(n):
    t = (n+1)//2
    m = t-1
    d = [((t>>i)+1)//2 for i in range(t.bit_length())]
    return [(m,m),*((x,2*t-x) for x in d),(2,1),(m,m),(m,m)]


def partition(n,short,rows):
    mod = n+1-short
    # The current residue is initial votes plus a signed displacement.
    pending = [(0,mod,0,'')]
    for pair in rows:
        new = []
        for l,h,delta,word in pending:
            q = pair[1] if word.endswith('1') else pair[0]
            step = q-1 if short and q>n//2+1 else q
            cut = mod-step-delta
            if l<cut:
                new.append((l,min(cut,h),delta+step,word+'0'))
            if h>cut:
                new.append((max(l,cut),h,delta+step-mod,word+'1'))
        pending = new
    assert sum(h-l for l,h,_,_ in pending)==mod
    return pending


def measure(n,plan):
    bad = 0
    dist = []
    for s in (0,1):
        index = {}
        end = 0 if s else n
        for l,h,delta,word in partition(n,s,plan):
            assert word not in index
            index[word] = h-l
            bad += h-l-int(l<=end-delta<h and word[-1]==str(s))
        dist.append(index)
    return sum(x*dist[1].get(w,0) for w,x in dist[0].items()),bad


def check_channel():
    data = rows('channels')
    assert [int(r['n']) for r in data]==[*range(5,258,2),*[2**i-1 for i in range(9,17)]]
    for row in data:
        n = int(row['n'])
        plan = program(n)
        w = len(plan)
        assert w==int(row['w'])
        assert int(row['vote_pairs'])==n*(n+1)
        assert int(row['switches'])+1==1<<(w-2).bit_length()
        for mode in ('live','lane0','lane1'):
            ports = plan if mode=='live' else [(r[int(mode[-1])],)*2 for r in plan]
            expected = tuple(int(row[mode+'_'+k]) for k in ('pairs','bad_states'))
            assert measure(n,ports)==expected
            if mode=='live':
                assert expected==(0,0)
            else:
                assert expected[0]>0
    print('Interval partitions including erased lanes:',len(data)*3)


def check_cycles():
    data = rows('cycles')
    assert len(data)==387
    counts = [0,0]
    for row in data:
        n,w,P,swap = (int(row[f]) for f in ('n','w','P','swap_first'))
        assert P==3*w and w==len(program(n)) and n>=17 and 2*w<n
        assert int(row['initial_pairs'])==n*(n+1)<<(2*P)
        assert int(row['layout_trials'])==2*(3*P-3+P%2)
        assert int(row['max_hops'])==3*P+1
        for s,side in enumerate(('line_','short_')):
            a,b = ('0','1') if s else ('1','0')
            action = [a*(2*w),(a+b)*w,a+b*(2*w-1)][swap]
            end = ([2*w,0,n-2*w] if s else [n-2*w,n,2*w-1])[swap]
            assert end==int(row[side+'end'])
            assert action.count('1')==int(row[side+'action_ones'])
            seen = []
            steady = None
            for l,h,delta,word in partition(n,s,program(n)):
                assert l+1==h and l+delta==(0 if s else n) and word[-1]==str(s)
                seen.append((word+action).count('1'))
                if l==end:
                    steady = word+action
            assert (min(seen),max(seen))==tuple(int(row[side+k]) for k in ('min','max'))
            assert steady==row[side+'steady_word']
            ones = steady.count('1')
            assert ones==int(row[side+'steady_ones'])
            if swap==1:
                assert ones==w+(2 if s else w-4)
                if not s:
                    counts[int(2*ones>P)] += 1
            else:
                assert (2*ones>P)==(s==(swap//2))
    assert counts==[7,122]
    print('Cycle checks, steady words and all initial counts:',len(data))


def explicit(n,s):
    center = (n+1)//2
    skip = s<<(center-1)

    @lru_cache(None)
    def roll(mask,j):
        assert 1<=j<=n and j!=center
        while 1<=j<=n:
            bit = 1<<(j-1)
            delta = 1 if mask&bit else -1
            mask ^= bit
            j += delta
            if s and j==center:
                j += delta
        return mask,int(j>n)

    plan = program(n)
    expected = ['']*(n+1-s)
    for l,h,_,word in partition(n,s,plan):
        assert h==l+1
        expected[l] = word
    words = set()
    for initial in range(1<<n):
        mask,y,record = initial,0,''
        for row in plan:
            mask,y = roll(mask,row[y])
            record += str(y)
        assert record==expected[(initial&~skip).bit_count()]
        assert (mask&skip)==(initial&skip)
        assert y==s and (mask&~skip).bit_count()==(0 if s else n)
        words.add(record)
    roll.cache_clear()
    return [n,'short' if s else 'line',1<<n,len(words)]


def tables():
    out = [['n','shape','physical_maps','distinct_words']]
    for n in range(5,18,2):
        for s in (0,1):
            out.append(explicit(n,s))
    return [out]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[0])
