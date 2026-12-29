"""Rebuild the two encounters without the single-cart simulator.

Count up from the last stroke and store only a boolean for the loose plate.
The direct turn table is shared with the independent two-cart audit.
"""
from collections import Counter
from random import Random
from audit import shift
from world import read


def reconstruct(source, v):
    seed,life,t,heavy,light,n,period = (int(source[k]) for k in
        'seed life target heavy light hit period'.split())
    tile,j = int(v['tile']), int(v['phase'])
    g = Random(seed)
    def panel():
        return tuple(map(int,format(g.getrandbits(36),'036b')[::-1]))
    escort = panel()
    g.randrange(144)
    board = panel()

    def advance(s, miss=False, mute=False, extra=-1):
        p,h,ages,flipped=s
        u=p//4
        struck=u==(h+3)%6 and ages[h]<life and not (mute and h==t)
        change=((u==tile) and flipped) != struck
        q,e=shift(p,1-board[u] if change else board[u])
        a=[min(life,k+1) for k in ages]
        if extra>=0:
            a[extra]=0
        if miss:
            assert e==t
        elif e>=0:
            a[e]=0
        return q,(h+1)%6,tuple(a),flipped!=(u==tile)

    def orbit(s):
        seq=[]
        seen={}
        while s not in seen:
            assert len(seq)<32768
            seen[s]=len(seq)
            seq.append(s)
            s=advance(s)
        return seq[:seen[s]],seq[seen[s]:]

    def classify(ring):
        wet=[s[2][t]<life for s in ring]
        if not all(wet):
            return 'I' if any(wet) else 'N'
        taps=[s for s in ring if s[1]==t and s[0]//4==(t+3)%6]
        if not taps:
            return 'W'
        for s in taps:
            seen=set()
            while s[2][t]<life:
                if s in seen:
                    return 'D'
                assert len(seen)<32768
                seen.add(s)
                s=advance(s,mute=True)
        return 'R'

    s=(light,0,(life,)*6,False)
    for i in range(n):
        assert s[0]//4!=tile
        q=s[1]
        tap=s[0]//4==(q+3)%6 and s[2][q]<life
        assert tap==(i==n-1)
        if q==t:
            assert tap==(s[2][q]<life)
        heavy,edge=shift(heavy,escort[heavy//4])
        s=advance(s,extra=edge)
    assert q==t
    front,normal=orbit(s)
    assert len(normal)==period and classify(normal)=='R'
    assert all(x[0]//4!=tile and not x[3] for x in front+normal)
    start=min(normal,key=lambda x:(x[1],x[0],tuple(-a for a in x[2])))
    k=(normal.index(start)+j)%period
    a=normal[k:]+normal[:k]
    b=[(*x[:3],True) for x in a]
    assert all(advance(x)==b[(i+1)%period] for i,x in enumerate(b))
    assert classify(b)=='R'
    ordinary={(x[0]//4,y[0]//4) for x,y in zip(a,a[1:]+a[:1])}

    def accident(start):
        f,r=orbit(advance(start,miss=True))
        code=classify(r)
        states=f+r+r[:1]
        gaps=[i for i,x in enumerate(states) if x[2][t]==life]
        dry=gaps[0] if gaps else -1
        wet=next((i for i,x in enumerate(states)
                  if dry>=0 and i>dry and x[2][t]<life),-1)
        stable=(gaps[-1]+1 if gaps else 0) if code=='R' else -1
        back=1+len(f)
        off=-1
        end={'D':'dispensable'}.get(code,code) if code!='R' else 'other'
        if len(r)==period and r[0] in a+b:
            h=a if r[0] in a else b
            z=h.index(r[0])
            assert r==h[z:]+h[:z]
            off=(z-back)%period
            if code=='R':
                end=('offset_' if off else '')+('A' if h is a else 'B')
        return (code,dry,wet,stable,back,off),end,f,r

    old,side,prefix,ring=accident(a[0])
    assert old==('R',*(int(v[x]) for x in
                      'first_dry first_wet first_stable first_back shift'.split()))
    assert side in ('B','offset_B')
    assert sum(x[0]//4==tile for x in prefix)==int(v['touches'])
    route=[a[0]]+(prefix+ring+ring[:1])[:old[2]+1]
    assert any((x[0]//4,y[0]//4) not in ordinary for x,y in zip(route,route[1:]))
    second,end,_,_=accident(b[0])
    assert second==(v['next_code'],*(int(v[x]) for x in
                    'next_dry next_wet next_stable next_back next_shift'.split()))
    # A single remaining tick permits the first dry reading at the end of tick zero.
    assert second[1]==old[1]>=0
    out=('lost' if second[0]!='R' else 'faster' if second[3]<old[3]
         else 'slower' if second[3]>old[3] else 'equal')
    assert v['outcome']==out
    if old[-1]:
        return None
    third=-2
    if end in ('A','B'):
        nxt=(a if end=='A' else b)[0]
        more=accident(nxt)[0]
        assert more==(old if end=='A' else second)
        third=more[3]
    return out,end,third


def audit():
    key=lambda r:tuple(r[q] for q in ('batch','life','ring'))
    extra=lambda r:(*key(r),r['seed'],r['target'],r['phase'],r['tile'])
    repeats={extra(r):r for r in read('repeat.csv')}
    for panel,events in [('panel.csv','control.csv'),('board.csv','episodes.csv')]:
        records={key(r):r for r in read(panel)}
        stats=Counter()
        for v in read(events):
            row=records[key(v)]
            assert v['target']==row['target'] and v['seed']==row['seed']
            result=reconstruct(row,v)
            stats['tested']+=1
            if result is None:
                continue
            out,end,third=result
            stats['aligned']+=1
            if events=='control.csv':
                r=repeats.pop(extra(v))
                assert (out,end,third)==(r['trained'],r['keep'],int(r['third']))
            else:
                assert end==v['destination'] and third==int(v['third'])
            if end=='B':
                stats[out]+=1
        print('Second implementation',events,dict(stats),flush=True)
    assert not repeats


if __name__=='__main__':
    audit()
