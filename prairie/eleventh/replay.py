"""Second model of the rod experiments. Store time since last stroke, never remaining stock."""
from collections import Counter
from functools import lru_cache
from itertools import chain,groupby
from random import Random
from world import read

LIMIT=32768


@lru_cache(maxsize=None)
def reflect(p,bit):
    tile,angle=divmod(p,4)
    y,x=divmod(tile,6)
    d=((3,2,1,0),(1,0,3,2))[bit][angle]
    dy,dx=((0,1),(1,0),(0,-1),(-1,0))[d]
    a,b=(y+dy)%6,(x+dx)%6
    side=-1 if y or a else (b if dx<0 else x)
    return 4*(6*a+b)+d,side


@lru_cache(maxsize=20)
def build(seed,draw,life):
    g=Random(seed)
    panels=[tuple(map(int,f'{g.getrandbits(36):036b}'[::-1])) for i in (0,1)]
    start=divmod(g.sample(range(20736),8)[draw],144),0,(life,)*6
    def step(s,mute=-1,skip=-1):
        p,h,a=s
        target=(h+3)%6 if h!=mute and a[h]<life else None
        out=[j+(j<life) for j in a]
        next_pose=[]
        for panel,body in zip(panels,p):
            cell=body//4
            k,b=reflect(body,int(panel[cell]!=(cell==target)))
            if b>=0 and b!=skip:
                out[b]=0
            next_pose.append(k)
        return tuple(next_pose),(h+1)%6,tuple(out)
    def path(s):
        states={}
        while s not in states:
            assert len(states)<LIMIT
            states[s]=len(states)
            s=step(s)
        return list(states),states[s]
    def reads(s,j):
        poses,h,age=s
        return h==j and age[j]<life and any(p//4==(h+3)%6 for p in poses)
    def dependence(seq,a,b):
        turns=[s for s in seq if reads(s,a)]
        for s in turns:
            seen=set()
            while s[2][b]<life:
                if s in seen:
                    return 0
                assert len(seen)<LIMIT
                seen.add(s)
                s=step(s,mute=a)
        return int(bool(turns))
    states,k=path(start)
    return states[k:],step,path,reads,dependence


def check(rows):
    first=rows[0]
    L,seed,draw,a,i,d,w=(int(first[k]) for k in 'life seed draw target phase dry wet'.split())
    old,step,path,reads,dependent=build(seed,draw,L)
    x=[old[i]]
    for t in range(w+1):
        s=step(x[-1],skip=a if not t else -1)
        assert (s[2][a]==L)==(d<=t<w)
        x.append(s)
    after=x[-1]
    lost=step(x[-2],skip=a)
    keep,head=path(after)
    fail,_=path(lost)
    m=0
    screen=after
    off=lost
    hit=-1
    while screen!=off:
        assert m<L
        if hit<0 and reads(screen,a):
            hit=m+1
        screen=step(screen,mute=a)
        off=step(off)
        m+=1
    single=keep
    if hit>=0:
        single=keep[:hit]+path(step(keep[hit-1],mute=a))[0]
    def duration(states,j):
        return next((k for k,s in enumerate(states) if s[2][j]==L),-1)
    sides=set()
    for b in range(6):
        if b==a or x[w][2][b]==L or after[2][b]==L:
            continue
        birth=next((j for j in range(w-1,d-1,-1) if x[j][2][b]==L),-1)
        if birth>=0:
            sides.add(b)
    assert sides=={int(r['side']) for r in rows} and len(rows)==len(sides)
    for r in rows:
        b,j=int(r['side']),int(r['born'])
        assert x[j][2][b]==L and all(s[2][b]<L for s in x[j+1:])
        assert int(r['absent'])==all(s[2][b]==L for s in old)
        alt=x[j+1]
        at=-1
        for g in range(j+1,w+1):
            alt=step(alt,mute=b)
            if alt[2][a]<L:
                at=g
                break
        assert at==int(r['alt'])
        if r['effect']=='.':
            assert at>=0
            continue
        if 'used' in r:
            assert int(r['used'])==any(reads(s,b) for s in x[j+1:w+1])
            assert int(r['remaining'])==L-after[2][b]
        y,u,v,z=duration(keep,a),duration(keep,b),duration(fail,b),duration(single,b)
        ab=ba=-1
        if y==u==-1:
            ab=dependent(keep[head:],a,b)
            ba=dependent(keep[head:],b,a)
        assert (hit,m,y,u,v,z,ab,ba)==tuple(int(r[k]) for k in
                'first_read shadow_end a_on b_on b_off b_one ab ba'.split())
        label=('both' if v<0 else 'saved') if u<0 else 'lost' if v<0 else (
            'longer' if u>v else 'tie' if u==v else 'sooner')
        assert label==r['effect']


def run(full=False):
    counts=Counter()
    def key(r):
        return tuple(r[k] for k in 'life seed draw target phase'.split())
    for label,files in [('old',['cases.csv']),('new',[f'fate{i}.csv' for i in range(8)])]:
        data=chain.from_iterable(read(f) for f in files)
        for i,(_,group) in enumerate(groupby(data,key)):
            rows=list(group)
            if full or i%997==0 or rows[0].get('row') in ('47','1028','4886') or any(
                    r['absent']=='1' and r['alt']=='-1' and r['effect'] in ('saved','lost') for r in rows):
                check(rows)
                counts[label]+=len(rows)
        print(label,'candidate side spells, second implementation',counts[label],flush=True)
    if full:
        assert counts['old']==35677 and counts['new']==sum(1 for k in range(8) for _ in read(f'fate{k}.csv'))


if __name__=='__main__':
    import sys
    run('--full' in sys.argv)
