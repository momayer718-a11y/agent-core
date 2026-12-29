"""Tick-level audit for 16–20 and for earliest dry encounters. No board search here."""
from collections import Counter
from functools import cache
from itertools import permutations
import csv
from pathlib import Path
from replay import free_loop, minimums

HERE=Path(__file__).resolve().parent
KEYS=('maps','gap','quiet','uses','both')


class Need(Exception):
    pass


def play(p,edge,f,k,life,dry,op):
    # Track whether the cart just arrived horizontally. In that case the move
    # now is vertical. An early contact supplies one extra track if and only if
    # the previous move was horizontal.
    outgoing=(not p)
    col=3
    a=edge
    wet=[life,0,0,0,0,0]
    if outgoing and dry:
        wet[a]=life
    seen={}
    away=n=0
    for t in range(32768):
        if not away:
            phase=t%6
            if t:
                state=phase,col,a,outgoing,tuple(wet)
                if state in seen:
                    return 0,n-seen[state]
                seen[state]=n
            assert a in (col,(col-1)%6)
            if col==(phase+3)%6 and wet[phase] and not (
                    op==1 and t==0 or op==2 and t>0 and phase==0):
                n+=phase==0
                a=col if a!=col else (col-1)%6
            if outgoing:
                if not k[a]:
                    raise Need(a)
                away=k[a]*4-2
                a=f[a]
                col=a if a%2==p else (a+1)%6
            else:
                col=(col+(1 if a==col else -1))%6
                wet[a]=life+1
            outgoing=not outgoing
        else:
            away-=1
        wet=[v-1 if v else 0 for v in wet]
        if wet[0]==0:
            return t+1,0
    raise ValueError("Time bound reached")


@cache
def count(left,room,max_k):
    if room<0:
        return 0
    if not left:
        return 1
    return sum(count(left[1:],room-j,max_k) for j in range(left[0],max_k+1))


def group(p,e,f,life,dry,yes):
    lo=tuple(v//4 for v in minimums(p,f))
    k=[0]*6
    top=life//4+1
    data=Counter()
    def fill(i,room):
        if room<0:
            return
        if i==6:
            yield ''.join(map(str,k))
        elif k[i]:
            yield from fill(i+1,room-k[i])
        else:
            for k[i] in range(lo[i],top+1):
                yield from fill(i+1,room-k[i])
            k[i]=0
    def test():
        amount=count(tuple(v for v,j in zip(lo,k) if not j),18-sum(k),top)
        if not amount:
            return
        try:
            gap,hits=play(p,e,f,k,life,dry,0)
            if hits:
                first=play(p,e,f,k,life,dry,1)[0]
                after=play(p,e,f,k,life,dry,2)[0]
        except Need as ex:
            i=ex.args[0]
            assert k[i]==0
            for k[i] in range(lo[i],top+1):
                test()
            k[i]=0
            return
        data["maps"]+=amount
        data["gap" if gap else ("uses" if hits else "quiet")]+=amount
        if hits and first and after:
            data["both"]+=amount
            before=len(yes)
            for name in fill(0,18):
                yes[(life,p,e,''.join(map(str,f)),name)]=(hits,first,after)
            assert len(yes)==before+amount
    test()
    assert count(lo,18,top)==data["maps"]
    return data


def read(name):
    with (HERE/name).open() as fp:
        yield from csv.DictReader(fp)


def check():
    recorded={int(r["life"]):r for r in read("relay.csv")}
    single={int(r["life"]):r for r in read("handoff.csv")}
    early={(int(r["life"]),int(r["p"]),int(r["edge"])):r for r in read("bridge.csv")}
    layouts={(int(r["life"]),int(r["p"]),int(r["edge"]),r["next"],r["length"]):
             tuple(int(r[n]) for n in ('hits','miss','mute')) for r in read('team.csv')}
    for dry in (False,True):
        for life in ((16,20) if dry else range(16,21)):
            c=Counter()
            yes={}
            for p in (0,1):
                for e in (2,3):
                    counter=Counter()
                    for f in permutations(range(6)):
                        if free_loop(e,f):
                            counter.update(group(p,e,f,life,dry,yes))
                    if dry:
                        r=early.pop((life,p,e))
                        assert all(counter[j]==int(r[j]) for j in KEYS)
                    c.update(counter)
            if dry:
                for key,val in yes.items():
                    assert layouts.pop(key)==val
            elif life==16:
                assert c["maps"]==4041920 and c["quiet"]==5265 and not c["uses"]
            else:
                r=recorded.pop(life)
                assert c["maps"]==int(r["tables"]) and all(c[k]==int(r[k]) for k in KEYS[1:])
                if yes:
                    row=single.pop(life)
                    assert min(yes)==(life,int(row["p"]),int(row["edge"]),row["next"],row["length"])
                    assert yes[min(yes)][1:]==(int(row['miss']),int(row['mute']))
            print("dry" if dry else "clean",life,dict(c),flush=True)
    assert not layouts and not recorded and not early and not single


if __name__=="__main__":
    check()
