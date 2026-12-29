"""Reconstruct a matched pair at a common clock, then follow each omitted stroke.

Only the previously designated discovery board includes the two artificial swaps.
"""
from math import lcm
import sys
from audit import rebuild, classify, walk, when
from world import read,emit

DETAIL=('seed life draw target owner delay phase newphase path exchange tick '
        'rod pose_a pose_b nominal_a nominal_b laid_a laid_b '
        'q0 q1 q2 q3 q4 q5 after_a after_b remaining')
NAMES=['life','seed','draw','target','phase','owner']
KEYS=[(24,937305,1,5,7,0),(24,1288322,5,4,27,1),(28,1389118,3,5,7,0)]


def chosen():
    key=lambda r:tuple(int(r[k])for k in NAMES)
    candidates=[r for r in read('risk.csv') if r['pens']==r['dates']=='1']
    assert len(candidates)==10 and key(candidates[0])==KEYS[1]
    assert [key(r) for r in candidates if r['each']=='1']==KEYS[2:]
    for item in KEYS:
        life,seed,*_=item
        path='route.csv' if seed<1200000 else f'part{(seed-1200000)//65536}.csv'
        yield next(v for v in read(path) if key(v)==item)


def pair(r):
    u,advance,initial,after,_,_=rebuild(r)
    life,seed,draw,target,i,owner=(u[k] for k in NAMES)
    j=u['good']
    assert j>=0 and not u['weak'] and u['budget']
    clock=u['entry']+j
    while clock%len(initial):
        clock+=len(after)
    old=initial[i]
    new=after[j]
    # Do not reset either clock. Start the two histories at the identical state.
    a=b=old
    for step in range(clock):
        a=advance(a)[0]
        b=advance(b,omit=owner if step==0 else -1)[0]
    assert (a,b)==(old,new)
    assert old[2]==new[2] and old[owner]==new[owner] and old[3][target]==new[3][target]
    for side in (0,1):
        for swap in range(2 if seed==937305 else 1):
            ref=(old,new)[side]
            s=ref
            if swap:
                film=list(s[3])
                film[4]=(new,old)[side][3][4]
                s=(*s[:3],tuple(film))
            assert advance(s)[1][owner]==target and advance(s)[1][1-owner]!=target
            pre,ring=walk(advance(s,omit=owner)[0],advance)
            assert classify(ring,advance,target,life)=='R'
            dry,wet,stable=when(pre,ring,target,life)
            if seed==937305:
                assert (dry,stable)==[[(12,264),(-1,0)],[(-1,0),(12,84)]][side][swap]
            else:
                assert (dry,wet,stable)==((-1,-1,0) if side else (u['dry'],u['wet'],u['stable']))
            for t in range(max(lcm(len(initial),len(after)),u['stable']+1)):
                v,writes=advance(s,omit=owner if not t else -1)
                ref,normal=advance(ref)
                coat=list(writes)
                if not t:
                    coat[owner]=-1
                yield (seed,life,draw,target,owner,clock,i,j,('old','new')[side],swap,t,s[2],
                       *s[:2],*normal,*coat,*(life-z for z in s[3]),*v[:2],life-v[3][target])
                s=v


def data():
    for item in chosen():
        yield from pair(item)


if __name__=='__main__':
    emit('trace.csv',DETAIL,data(),'--write' in sys.argv)
