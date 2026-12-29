"""Full traversal of the order tree. Do not merge prefixes with equal states."""
from collections import Counter
from functools import cache
from separate import BASE,advance,role,pulse,MOUNTS,read,clear


@cache
def moves(x,y,m):
    options = []
    for j in range(4):
        a = -1 if x[3]==3 else 1
        p = pulse(j,m,a)
        q = pulse(j,m,1)
        u,i = advance(x,a,p,3,3)
        v,h = advance(y,1,q,3,3)
        options.append((u,v,int(p!=q),int(i==1 and h!=1),int(i==2 and h!=2),
                        int(h==1 and i!=1),int(h==2 and i!=2),role(u,m),role(v,m)))
    return options


def tally(key,n):
    a,b,seen = key
    def entry(i):
        choice = i!='none'
        good = int(seen and i=='shaft')
        return good,choice-good,seen-good,2-seen-choice+good
    p,q = entry(a),entry(b)
    vector = (1,seen,*p,*q,p[0] & q[0],p[0]>q[0],p[0]<q[0],not p[0]+q[0],
              a=='shaft',b=='shaft',a=='none',b=='none')
    return [n*x for x in vector]


def audit():
    # Reversing one mount is an involution on its rod face and arrival tick.
    # Check every local transition on the ten-day paths for all four mounts.
    days,dates,ages,changes,bills,final = (Counter() for i in range(6))
    names = {}

    def consider(tag,w,m,t,origin,group,seen,a,b,g,h,l,r):
        if tag not in names:
            names[tag] = [str(m),'1 1','',str(t),origin,group,
                          str(seen*(1<<m)),a,b,*map(str,(g,h,l,r))]
            names[tag][2] = ''.join(str((w>>n)&3) for n in range(18,-1,-2))

    for m in (0,1):
        def visit(x,y,day,w,seen,slip,origin,group,g,h,l,r):
            t = day+1
            for j,(u,v,mark,ga,gb,la,lb,a,b) in enumerate(moves(x,y,m)):
                hit = seen|mark
                word = 4*w+j
                G,H,L,R = g+ga,h+gb,l+la,r+lb
                s,o,cl = slip,origin,group
                days[t,a,b,hit] += 1
                if not s and u[3]==3:
                    s,o = t,a
                if s and s<=6 and t<=s+4:
                    ages[t-s,a,b,hit] += 4**(11-t)
                    if t==s+4:
                        changes[o,a,hit] += 4**(11-t)
                        cl = 'rest'
                        if hit and o!=a and 'none' not in (o,a):
                            cl = 'corrected' if a=='shaft' else 'reversed'
                if t!=10:
                    visit(u,v,t,word,hit,s,o,cl,G,H,L,R)
                    continue
                dates[s] += 4
                final[a,b,hit] += 4
                bills[cl,G,H,L,R] += 4
                price = G+H-L-R
                tags = [cl+'_'+('gain' if price>0 else 'loss' if price<0 else 'tie')]
                if not s:
                    tags.append('no_trigger')
                if s==10:
                    tags.append('last_trigger')
                if hit:
                    if a=='shaft':
                        tags.append('tp')
                        if b!='shaft':
                            tags.append('live_only')
                    else:
                        tags.append('fn')
                        if b=='shaft':
                            tags.append('clamp_only')
                        if a!='none':
                            tags.extend(['fp','both_errors'])
                else:
                    if a!='none':
                        tags.append('fp')
                    if 0<s<10:
                        tags.append('no_exposure')
                for tag in tags:
                    if tag not in names:
                        consider(tag,word,m,s,o,cl,hit,a,b,G,H,L,R)
        visit(BASE,BASE,0,0,0,0,'none','outside',0,0,0,0)

    for filename,counts in [('days',days),('ages',ages)]:
        for z in read(filename):
            t = int(next(iter(z.values())))
            rows = [tally(key[1:],n*(4**(11-t) if filename=='days' else 1))
                    for key,n in counts.items() if key[0]==t]
            assert list(map(sum,zip(*rows)))==list(map(int,list(z.values())[1:]))
    for name,cnt in [('change',changes),('end',final)]:
        assert {(a,b,int(c)):int(n) for a,b,c,n in (x.values() for x in read(name))}==cnt
    assert {int(r['evening']):int(r['worlds']) for r in read('trigger')}==dates
    for z in read('bill'):
        test = [0]*10
        for (cl,g,h,l,r),n in bills.items():
            if z['group'] in ('all',cl):
                vals = (1,g+h>0,l+r>0,g,h,l,r,g+h>l+r,g+h==l+r,g+h<l+r)
                for k,b in enumerate(vals):
                    test[k] += n*b
        assert test==list(map(int,list(z.values())[1:]))
    assert names=={z['kind']:list(z.values())[1:] for z in read('first_examples')}
    # Exercise both cam faces, all mounting symmetries and all rod pairs.
    for a in range(-3,4):
        for b in range(-3,4):
            for i in range(2):
                if (abs(a),abs(b))[i]<max(abs(a),abs(b)):
                    continue
                for cam in (1,-1):
                    for j in range(4):
                        for m in (0,1):
                            reference = None
                            for mount in MOUNTS:
                                def rod(v):
                                    return ((v>0)-(v<0),abs(v),0)
                                z = rod(a*mount[0]),rod(b*mount[1]),i,0
                                n,g = advance(z,cam,pulse(j,m,cam,1,mount),3,3)
                                test = (n[0][0]*mount[0],n[1][0]*mount[1],
                                        n[0][1],n[1][1],*n[2:],g)
                                if reference is not None:
                                    assert test==reference
                                reference = test
    moves.cache_clear()
    clear()
    return sum(dates.values()),len(names)


if __name__=='__main__':
    print(audit())
