"""Independent two-cart check. Ages count up. Deflections use explicit turn tables."""
from collections import Counter
from functools import lru_cache
from math import gcd, lcm
from random import Random
import sys
from world import emit, read

CAP = 32768
COST = ('life seed draw target phase newphase when owner partner films omit '
        'p0 p1 rod ages code dry wet stable entry period')
TIMES = 'life seed draw target phase owner side period tick by time_left previous following total'
ARM = 'life seed draw target phase owner second_phase delay aligned old_pose new_pose old_films new_films'


@lru_cache(maxsize=288)
def shift(p,bit):
    tile, direction = divmod(p,4)
    # East, south, west, north. A mirror swaps the horizontal and vertical axes.
    after = ((3,2,1,0),(1,0,3,2))[bit][direction]
    row,col = divmod(tile,6)
    di,dj=((0,1),(1,0),(0,-1),(-1,0))[after]
    y,x=(row+di)%6,(col+dj)%6
    boundary = -1
    if y==row==0:
        boundary = x if dj<0 else col
    return 4*(6*y+x)+after,boundary


def build(seed,draw,life):
    gen=Random(seed)
    maps=[tuple(map(int,format(gen.getrandbits(36),'036b')[::-1])) for _ in range(2)]
    poses=divmod(gen.sample(range(20736),8)[draw],144)
    start=(*poses,0,(life,)*6)
    def advance(s,mute=-1,omit=-1):
        i,j,h,a=s
        focus=(h+3)%6
        active=h!=mute and a[h]<life
        v,e=shift(i,maps[0][i//4] ^ (active and i//4==focus))
        w,f=shift(j,maps[1][j//4] ^ (active and j//4==focus))
        u=[min(life,t+1) for t in a]
        if e>=0 and omit!=0:
            u[e]=0
        if f>=0 and omit!=1:
            u[f]=0
        return (v,w,(h+1)%6,tuple(u)),(e,f)
    return start,advance


def walk(s,advance):
    seen={}; steps=[]
    while s not in seen:
        assert len(steps)<CAP
        seen[s]=len(steps)
        steps.append(s)
        s=advance(s)[0]
    return steps[:seen[s]],steps[seen[s]:]


def classify(cycle,f,t,life):
    if any(v[3][t]==life for v in cycle):
        return 'I' if any(v[3][t]<life for v in cycle) else 'N'
    consult=[s for s in cycle if s[2]==t and (t+3)%6 in (s[0]//4,s[1]//4)]
    if not consult:
        return 'W'
    for s in consult:
        seen=set()
        while s[3][t]<life:
            if s in seen:
                return 'D'
            assert len(seen)<CAP
            seen.add(s)
            s=f(s,mute=t)[0]
    return 'R'


def when(front,cycle,t,life):
    seq=front+cycle
    dry=[j for j,s in enumerate(seq) if s[3][t]==life]
    d=dry[0] if dry else -1
    w=next((i for i,r in enumerate(seq+cycle[:1]) if d>=0 and i>d and r[3][t]<life),-1)
    return d,w,(dry[-1]+1 if dry else 0) if all(s[3][t]<life for s in cycle) else -1


def schedule(cycle,f,t,life,confirm=False):
    n=len(cycle)
    due=[]
    for j,r in enumerate(cycle):
        _,a=f(r)
        if t in a:
            due.append((j,tuple(i for i,x in enumerate(a) if x==t)))
    checks=[]
    for k,(j,car) in enumerate(due):
        before=(j-due[k-1][0])%n or n
        after=(due[(k+1)%len(due)][0]-j)%n or n
        assert cycle[j][3][t]+1 == before
        safe=len(car)==2 or before+after<=life
        if confirm:
            for who in car:
                v=f(cycle[j],omit=who)[0]
                assert v[3][t]<life
                for dt in range(1,life+1):
                    if v==cycle[(j+dt)%n]:
                        break
                    v=f(v)[0]
                    assert v[3][t]<life
                else:
                    assert v==cycle[(j+life+1)%n]
        checks.append((j,car,before,after,safe))
    return checks


def rebuild(v):
    u={k:int(x) for k,x in v.items()}
    life,seed,draw,t,i,who=(u[k] for k in 'life seed draw target phase owner'.split())
    s,f=build(seed,draw,life)
    prefix,base=walk(s,f)
    assert len(prefix)==u['start'] and len(base)==u['period']
    assert classify(base,f,t,life)=='R'
    x=base[i]
    writes=f(x)[1]
    assert writes[who]==t and writes[1-who]!=t
    front,ring=walk(f(x,omit=who)[0],f)
    assert len(front)+1==u['entry'] and len(ring)==u['newperiod']
    assert ring[0] not in base and classify(ring,f,t,life)=='R'
    assert when(front,ring,t,life)==(u['dry'],u['wet'],u['stable'])
    taken={(c,v[c]//4,w[c]//4) for c in (0,1) for v,w in zip(base,base[1:]+base[:1])}
    path=[x]+front+ring
    first=next(j for j in range(1,u['wet']+1)
               if any((c,path[j][c]//4,path[j+1][c]//4) not in taken for c in (0,1)))
    assert first==u['novel']
    a=schedule(base,f,t,life)
    b=schedule(ring,f,t,life)
    old,new=[sum(len(p[1]) for p in z) for z in (a,b)]
    assert (old,new)==(u['old_count'],u['new_count'])
    assert u['budget']==(new*len(base)<=old*len(ring))
    assert sum(not e[-1] for e in b)==u['weak']
    aligned=[]
    times=set((dt-u['entry'])%len(ring)
              for dt in range(0,lcm(len(base),len(ring)),len(base)))
    for j,car,before,after,safe in b:
        y=ring[j]
        if j in times and car==(who,) and x[who]==y[who] and x[2]==y[2] and x[3][t]==y[3][t]:
            aligned.append((j,safe,x[1-who]==y[1-who]))
    for count,mark,tests in [('pairs','first',[r[0]for r in aligned]),
                             ('safe','good',[j for j,h,g in aligned if h]),
                             ('same','both',[j for j,h,g in aligned if h and g])]:
        assert len(tests)==u[count] and min(tests,default=-1)==u[mark]
    if u['safe'] and not u['weak']:
        schedule(ring,f,t,life,True)
    return u,f,base,ring,a,b


def lead(data):
    qualifiers=[r for r in data if int(r['safe']) and r['weak']=='0']
    if not qualifiers:
        return [],[],[]
    r=min(qualifiers,key=lambda v:(-int(v['budget']),-int(int(v['same'])>0),
                                   *(int(v[k]) for k in 'life seed draw target phase good'.split())))
    u,f,base,ring,a,b=rebuild(r)
    life,seed,draw,t,i,who=(u[k] for k in 'life seed draw target phase owner'.split())
    j=u['both'] if u['same'] else u['good']
    day=u['entry']+j
    while day % len(base):
        day+=len(ring)
    x,y=base[i],ring[j]
    assert (day-u['entry'])%len(ring)==j
    q=lambda s:'.'.join(str(life-i) for i in s[3])
    tag=(life,seed,draw,t,i,who)
    one=[(*tag,j,day,int(x[:2]==y[:2]),x[1-who],y[1-who],q(x),q(y))]
    times=[]
    for label,cycle,cal in [('old',base,a),('new',ring,b)]:
        for tick,by,g,h,ok in cal:
            times.append((*tag,label,len(cycle),tick,''.join(map(str,by)),
                          life-cycle[tick][3][t],g,h,g+h))
    trials=[]
    for z,pos in enumerate((x,y)):
        for v,marks in enumerate((x,y)):
            body=list(x)
            body[1-who]=pos[1-who]
            body[3]=marks[3]
            s=tuple(body)
            assert s[3][t]==x[3][t] and f(s)[1][who]==t and f(s)[1][1-who]!=t
            for omit in [0,1]:
                ff,cc=walk(f(s,omit=who if omit else -1)[0],f)
                verdict=classify(cc,f,t,life)
                dry,wet,stable=when(ff,cc,t,life)
                trials.append((life,seed,draw,t,i,j,day,who,z,v,omit,*s[:3],q(s),verdict,
                               dry,wet,stable if verdict=='R' else -1,len(ff)+1,len(cc)))
    return one,times,trials


def check(data,full):
    verified=0
    for i,r in enumerate(data):
        if full or (int(r['safe']) and r['weak']=='0') or i%97==0:
            rebuild(r)
            verified+=1
    print('Reconstructed altered orbits, confirming each isolated miss for the robust matches:',
          verified,flush=True)


if __name__=='__main__':
    data=list(read('route.csv'))
    check(data,'--full' in sys.argv)
    for name,header,rows in zip(['history.csv','cycle.csv','trials.csv'],[ARM,TIMES,COST],lead(data)):
        emit(name,header,rows,'--write' in sys.argv)
