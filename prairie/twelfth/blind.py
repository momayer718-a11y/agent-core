"""Post hoc stock bound. Uses only the recorded output patterns, no dynamics."""
from collections import Counter
from tables import read


def unchanged(y,v,start):
    delta=0
    for j in range(len(y)):
        k=(start+j)%len(y)
        delta+=int(v[k])-int(y[k])
        # End stocks on the two paths at the arrival times of source tick k.
        if int(y[k])+delta not in (0,1) or 1-int(y[(k+1)%len(y)])+delta not in (0,1):
            return False
    return delta==0


def check():
    good=0
    for t,c in zip(read("tracks"),read("cycles"),strict=True):
        if t["rank"]!="1":continue
        assert t["mode"]=="0" and t["cap"]=="1"
        y=c["y"]
        p=len(y)
        rotations={y[r:]+y[:r] for r in range(p)}
        seen=0
        for i in range(p):
            j=(i+1)%p
            if y[i]==y[j]:continue
            a=list(y);a[i],a[j]=a[j],a[i]
            v="".join(a)
            assert v not in rotations
            assert all(unchanged(y,v,k) for k in range(p) if k!=j)
            seen+=1
        assert seen>=2
        good+=1
    assert good==628
    counts=Counter()
    for z in read("stress"):
        y,v=z["y"],z["v"]
        safe=sum(unchanged(y,v,k) for k in range(len(y)))
        assert safe<=int(z["wrong"])
        if safe:counts[v]=safe
    assert counts=={"0001110":7,"0010110":6,"0010101":5,"0001101":6}
    print("Every strict example admits a non-rotation. Unchanged deliveries:",dict(counts))


if __name__=="__main__":
    check()
