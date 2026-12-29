"""Row reduction audit. Check actual timed runs, then visit every allowed timetable."""
from collections import Counter, defaultdict
import csv
from itertools import permutations, product
from proof import get_tables, HERE


def concrete(table, p):
    # The six physical starts of horizontal moves, identified by incoming directed state.
    by_edge = {e:z for z,(_,e) in enumerate(table) if e>=0 and (z//4)%2==p}
    assert len(by_edge)==6
    ff,kk=[],[]
    for i in range(6):
        z=by_edge[i]
        for t in range(1,73):
            z=table[z][0]
            if table[z][1]>=0:
                assert t%4==0 and z==by_edge[table[z][1]]
                ff.append(table[z][1])
                kk.append(t//4)
                break
        else:
            raise AssertionError("a static path did not return")
    assert sorted(ff)==list(range(6)) and sum(kk)<=18
    return tuple(ff),tuple(kk)


def far(road,start):
    z=start
    while True:
        if z//4 in (0,1):
            return False
        z=road[z][0]
        if z==start:
            return True


def raw(plain,turned,z,h):
    due=[h,0,0,0,0,0]
    seen={}
    hits=0
    for t in range(32768):
        key=(z,t%6,tuple(max(0,a-t) for a in due))
        if key in seen:
            return 'uses' if hits>seen[key] else 'quiet'
        seen[key]=hits
        x=t%6
        fire=z//4==(x+3)%6 and due[x]>t
        hits+=fire and x==0
        z,a=(turned if fire else plain)[z]
        if a>=0:
            due[a]=t+h+1
        if due[0]<=t+1:
            return 'gap'
    raise ValueError("budget")


def simple(p,start,f,durations,h,skip='none'):
    # Walk on the row one tick at a time. Off-row the clock still runs.
    # At a vertex there are two adjacent horizontal ports. The rod exchanges them.
    due=[h,0,0,0,0,0]
    coord=3
    moving=not p
    a=start
    seen={}
    hits=0
    asleep=0
    for t in range(32768):
        if not asleep:
            if not moving and t>0:
                key=(a,t%6,*(max(0,expiry-t) for expiry in due))
                if key in seen:
                    return 'uses' if hits>seen[key] else 'quiet'
                seen[key]=hits
            x=t%6
            assert a in (coord,(coord-1)%6)
            if (x+3)%6==coord and due[x]>t and not (
                    (skip=='first' and not t) or (skip=='later' and t and not x)):
                hits+=not x
                a=coord if a!=coord else (coord-1)%6
            if moving:
                asleep=durations[a]-2
                a=f[a]
                coord=a if a%2==p else (a+1)%6
            else:
                due[a]=t+h+1
                coord=(coord+(1 if a==coord else -1))%6
            moving=not moving
        else:
            asleep-=1
        if due[0]<=t+1:
            return 'gap'
    raise ValueError("budget")


def minimums(p,f):
    # A four-tick trip has exactly one off-row horizontal move. Longer trips are relaxed.
    mins = []
    for i,e in enumerate(f):
        dep = next(a for a in (i,(i+1)%6) if a%2!=p)
        dest = next(a for a in (e,(e+1)%6) if a%2==p)
        mins.append(4 if (dest-dep)%6 in (1,5) else 8)
    return tuple(mins)


def free_loop(mark,f):
    seen={mark}
    while True:
        before=len(seen)
        seen.update({f[j] for j in seen})
        if before==len(seen):
            return not seen.intersection({0,1,5})


def audit_boards():
    c=Counter()
    for seed in range(340000,340512):
        _,table,flip=get_tables(seed)
        for d in range(4):
            z=12+d
            p=d%2
            f,k=concrete(table,p)
            times=tuple(t*4 for t in k)
            assert all(t>=u for t,u in zip(times,minimums(p,f)))
            e=table[z][1] if p else (2 if d==0 else 3)
            assert far(table,z)==free_loop(e,f)
            a=raw(table,flip,z,16)
            b=simple(p,e,f,times,16)
            assert a==b,(seed,d,e,a,b)
            c[a]+=1
    print("Physical starts at column three:",dict(c),flush=True)


def check_all():
    with (HERE/"gate.csv").open() as fp:
        expected={(int(r['parity']),int(r['entry']),r['next']):r for r in csv.DictReader(fp)}
    fset=list(permutations(range(6)))
    histogram=defaultdict(Counter)
    domains={}
    n=0
    for p in [0,1]:
        for e in [2,3]:
            total=Counter()
            for f in fset:
                if not free_loop(e,f):
                    continue
                row=expected.pop((p,e,''.join(map(str,f))))
                low=minimums(p,f)
                if low not in domains:
                    domains[low]=[v for v in product(*(range(i,21,4) for i in low))
                                  if sum(v)<=72]
                c=Counter(simple(p,e,f,k,16) for k in domains[low])
                for label in ('gap','quiet','uses'):
                    assert c[label]==int(row[label]),(p,e,f,c,row)
                assert sum(c.values())==int(row['tables']) and not c['uses']
                total.update(c)
                n+=sum(c.values())
            histogram[p,e]=total
            print("Tick check",p,e,dict(total),flush=True)
    assert not expected and n==4041920
    print(n,"complete tables visited.")


if __name__=="__main__":
    audit_boards()
    check_all()
