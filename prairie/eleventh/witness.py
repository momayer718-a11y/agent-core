"""Independent replay of the published local examples. Ages grow instead of counting down."""
from collections import Counter
import sys
import loop
from loop import at, simulation
from sweep import feed
from world import read

LIMIT = 8192


def load():
    return [{k:int(v) for k,v in row.items()} for row in read('witness.csv')]


def order(v):
    return (-v['level'],) + tuple(v[k] for k in 'k n id draw life a phase b'.split())


def leaders(rows):
    good = [v for v in rows if v['flag']==2]
    return [min((v for v in good if v['k']==2),key=order),
            min(good,key=order),
            min((v for v in rows if v['flag']==3),key=order)]


def outcome(run, tile, life):
    if not run[1]:
        return -2
    z = {s[1][tile]<life for s in run[1]}
    return 1 if len(z)==2 else 2*int(z.pop())


def replay(v):
    n, i, draw, life, a, b, k, d, w = (v[x] for x in 'n id draw life a b k dry wet'.split())
    mirror, starts = feed(n,i)
    poses = divmod(starts[draw],4*n*n)
    saved = loop.CAP
    try:
        loop.CAP = LIMIT
        initial, move, path, dry, linked = simulation(n,mirror,poses,life)
    finally:
        loop.CAP = saved
    prefix, ring = path(initial)
    assert len(prefix)==v['prefix'] and len(ring)==v['period']
    assert all(not at(s,b) and s[1][a]<life for s in ring)
    assert not any(at(s,b) for s in prefix) if v['first_time'] else any(at(s,b) for s in prefix)
    assert linked(ring,a,a)==1 and at(ring[v['phase']],a) in (1,2)
    x = [ring[v['phase']]]
    times = []
    for j in range(w+1):
        if at(x[-1],a):
            times.append(j)
        assert (len(times)<=k) == (j<w)
        u = move(x[-1],skip=a if j<w else -1)
        assert (u[1][a]==life)==(d<=j<w)
        x.append(u)
    assert (len(times),times[0],times[-2],times[-1]) == (k+1,0,v['last'],w)
    assert x[w][1][b]<life and x[w+1][1][b]<life
    born = max(j for j in range(d,w) if x[j][1][b]==life)
    read = next(j for j in range(born+1,w+1) if at(x[j],b))
    assert v['late']==int(read>v['last'])
    # Remove the effect from the beginning of this wet interval. Release
    # on the same contact number, even if the alternate copy arrives earlier.
    count = sum(j<=born for j in times)
    alt = x[born+1]
    for j in range(born+1,w+1):
        count += bool(at(alt,a))
        alt = move(alt,cover=b,skip=a if count<=k else -1)
        assert alt[1][a]==life
    writer = at(x[w],a)
    other = next((p//4 for p in x[w][0] if p//4!=a),-1)
    assert (writer,other)==(v['writer'],v['aside'])
    on = x[w+1]
    off = move(x[w],skip=a)
    vec = [on,off]
    yes, no = path(on), path(off)
    assert dry(yes,b)==v['b_on'] and dry(no,b)==v['b_off']
    assert (v['b_on']==-1 and v['b_off']>0) if v['flag']==2 else (v['b_on']>0 and v['b_off']==-1)
    gap = v['gap']
    assert 1<=gap<=life
    for j in range(1,gap+1):
        assert vec[0][0]==vec[1][0]
        assert all(p==q or h==a for h,(p,q) in enumerate(zip(vec[0][1],vec[1][1])))
        assert bool(at(vec[0],a))==(j==gap)
        if j==gap:
            assert at(vec[0],a)==v['reader']
            hidden = move(vec[0],cover=a)
        vec = [move(s) for s in vec]
    assert vec[0][1]==vec[1][1] and vec[0][0]!=vec[1][0] and hidden==vec[1]
    if v['flag']==3:
        return x,times,born,read,move,path,dry,yes,no
    assert (outcome(no,a,life),outcome(no,b,life))==(v['a_final'],v['b_final'])
    grade = 0
    if dry(yes,a)==-1:
        ab, ba = linked(yes[1],a,b),linked(yes[1],b,a)
        assert (ab,ba)==(v['ab'],v['ba'])
        if ab==ba==1:
            grade = 1
            if other>=0:
                elsewhere = path(move(x[w],skip=other))
                ao, bo = dry(elsewhere,a),dry(elsewhere,b)
                # The screen stops the other-site run if all candidate helpers dry.
                assert bo==v['b_other']
                assert v['a_other']==ao or (v['a_other']==-2 and bo>=0)
                if ao==bo==-1:
                    grade = 2
                    if v['reader']==3-writer:
                        grade = 3
                        if v['b_final'] in (0,1):
                            grade = 4
                            if v['first_time'] and v['late']:
                                grade = 5
    assert grade==v['level']
    return x,times,born,read,move,path,dry,yes,no


def check(all_rows=False):
    rows = load()
    selected = leaders(rows)
    if all_rows:
        chosen = rows
    else:
        chosen = selected+rows[::101]
    for v in chosen:
        replay(v)
    print(len(chosen),'local representatives reconstructed. Scores:',Counter(v['level'] for v in chosen))
    for v in selected:
        data = replay(v)
        print('Lead',v,'contacts, first wet, first turn',data[1:4],
              'new and missed cycles',[(len(p),len(r)) for p,r in data[-2:]])


if __name__=='__main__':
    check('--full' in sys.argv)
