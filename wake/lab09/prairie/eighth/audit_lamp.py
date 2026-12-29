"""Checks on individual wall patterns, without any orbit lumping."""
from fractions import Fraction
from itertools import combinations,product
from math import comb
from audit import read
from audit_mirror import rates, change


def suffix(n,k,on):
    # Compute likelihoods of every suffix up to length five from each state.
    words = [tuple(int(i in ones) for i in range(n)) for ones in combinations(range(n),k)]
    index = {w:i for i,w in enumerate(words)}
    rows = []
    flow = [0]*len(words)
    for w in words:
        a = rates(w,on)
        out = [(index[change(w,i)],s) for i,s in enumerate(a[:-1]) if s]
        q = sum(s for _,s in out)
        assert q>=8 and q+a[-1]==16*n
        flow[index[w]] -= q
        for j,s in out:
            flow[j] += s
        # Under the constant clock, scaling every jump by 8/q conserves
        # the conditional jump probabilities and makes total jump mass 8.
        assert sum(Fraction(8*s,q) for j,s in out)==8
        rows.append((a[-1],out))
    # This also proves stationarity with weights q under the constant clock.
    assert not any(flow)
    vectors = {'':[1]*len(words)}
    for t in range(5):
        for chars in product('01',repeat=t):
            word = ''.join(chars)
            prev = vectors[word]
            vectors['0'+word] = [z*prev[j] for j,(z,_) in enumerate(rows)]
            vectors['1'+word] = [sum(m*prev[i] for i,m in out) for _,out in rows]
    return vectors


def audit_lamp():
    short = []
    checks = read('span.csv')[1:]
    requested = read('lamp.csv')[1:]
    for n in (8,10,12,14):
        for k in range(2,n//2,2):
            for on in (0,1):
                # Stationary prefix incoming weight equals reversed word
                # likelihood with the local circulation sign flipped.
                back = suffix(n,k,-on)
                front = suffix(n,k,on)
                tied = k==2 or on==0
                if tied:
                    assert back==front
                row = next(r for r in checks if r[:3]==list(map(str,(n,k,on))))
                assert row[4]==('identical' if tied else '5')
                for t in range(11):
                    den = comb(n,k)*(16*n)**t
                    probs = {}
                    for chars in product('01',repeat=t):
                        s = ''.join(chars)
                        left,right = back[s[:t//2][::-1]],front[s[t//2:]]
                        probs[s] = sum(x*y for x,y in zip(left,right))
                    assert sum(probs.values())==den
                    delta = {s:p-probs[s[::-1]] for s,p in probs.items() if p!=probs[s[::-1]]}
                    score = Fraction(sum(max(p,probs[s[::-1]]) for s,p in probs.items()),2*den)
                    best = max(delta,key=delta.get) if delta else ''
                    r = [n,k,on,t,len(delta),score,best,Fraction(delta.get(best,0),den)]
                    assert list(map(str,r))==requested.pop(0)
                    if not tied and t==5:
                        excess = 16384*n*(comb(n-7,k-3)-comb(n-7,k-4))
                        assert len(delta)==8 and delta['00111']==excess
                        assert set(map(abs,delta.values()))=={excess}
                        short.extend([str(n),str(k),'5',s,str(probs[s]),str(probs[s[::-1]]),str(den)]
                                     for s in delta)
    assert not requested and short==read('flashes.csv')[1:]
    print('Lamp: ungrouped meet-in-the-middle, 16 settings, 0 to 10 ticks')


def local(n,i):
    # Polynomial in the count of occupied slots on the union of both supports.
    coords = sorted({j%n for j in list(range(-4,4))+list(range(i-2,i+2))})
    out = [0]*(len(coords)+1)
    for bits in product((0,1),repeat=len(coords)):
        w = dict.fromkeys(range(n),0)
        w.update(zip(coords,bits))
        x = tuple(w.values())
        idle = rates(x,0)[-1]
        delta = lambda j: (idle-rates(change(x,j),0)[-1])//8
        a,b = delta(i),delta(0)
        h = rates(x,1)[0]-rates(x,0)[0]
        out[sum(bits)] += a*b*(b-a)*h
    return out


def local_proof():
    for n in (10,12):
        for i in range(n//2+1):
            out = local(n,i)
            expected = [0]*len(out)
            if i==3:
                expected[3:7] = [-2,2,-2,2]
            if i==5:
                if n==10:
                    expected[4:7] = [-8,0,8]
                else:
                    expected[4:8] = [-4,-4,4,4]
            assert out==expected
    print('Lamp: all local overlap types, including the ten-slot wrap')


if __name__=='__main__':
    local_proof()
    audit_lamp()
