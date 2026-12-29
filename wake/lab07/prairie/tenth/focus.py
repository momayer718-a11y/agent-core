"""Detail rows for strict matched re-openings and the inherited joint successes."""
from math import lcm
from bed import Bed,cycle,at,pack,encode,tsv,live,unpack,loss
from cohort import convert
from summaries import combined

COLUMNS = ('id reason day W U w_move u_move delta w_next u_next w_kind u_kind '
           'w_first u_first w_stable u_stable w_trace u_trace')


def rerun(e):
    b = Bed(*convert(e))
    h = unpack(e['before'])
    return b,b.roll(b.day(h,True)),b.roll(b.day(h))


def selected():
    for e,d,f,p,q in combined():
        speed = d['kind']=='new' and int(f['dx_both'])
        stable = e['joint']=='1' and p['sW']!='inf' and int(f['dx_win'])
        if not (speed or stable):
            continue
        b,W,U = rerun(e)
        count = 0
        for t in range(W.mu,W.mu+lcm(len(cycle(W)),len(cycle(U)))):
            w,u = at(W,t),at(U,t)
            x,y = b.day(w,True),b.day(u,True)
            k = tuple(s-z for s,z in zip(b.day(w),x))
            if k!=tuple(s-z for s,z in zip(b.day(u),y)):
                continue
            r,s = b.roll(x),b.roll(y)
            i,j = loss(r),loss(s)
            if speed and (live(x) or live(y) or not (i.stable and j.stable)):
                continue
            if stable and not j.failed:
                continue
            assert sum(k)>0 and not (stable and speed)
            count += 1
            yield (d['id'],'speed' if speed else 'hold',t+1,pack(w),pack(u),b.choose(w),
                   b.choose(u),pack(k),pack(x),pack(y),i.kind,j.kind,i.first,j.first,i.stable,
                   j.stable,encode(r),encode(s))
        assert count==int(f['dx_both' if speed else 'dx_win'])


def tables():
    return {'matches.tsv':tsv(COLUMNS,selected())}
