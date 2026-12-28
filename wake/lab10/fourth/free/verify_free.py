"""Independent fee table and direct geometric inspection."""
from itertools import product
from collections import Counter
from random import Random

SIZES={'H':7,'K':2,'N':11,'T':4}
ORDER={2:([11,7,4,2],[(8,10),(11,5),(4,9),(13,4),(14,12),(22,11)]),
       3:([2,4,7,11],[(22,10),(14,11),(15,5),(8,9),(9,4),(4,12)])}
CROSS={2:{7:4,4:7,2:11,11:2},3:{7:2,2:7,4:11,11:4}}
RING='abcdefghijklmnop'


def check(test,why):
    if not test:
        raise ValueError(why)


def distance(a,b):
    if 'x' in (a,b):
        return 3
    if a==b:
        return 0
    return 1 if (ord(a)-ord(b))%16 in [1,15] else 3


def prices(g,a):
    return [int(a not in 'LB' or v in (11,13,9,15)) for v,n in ORDER[g][1]]


def charge(g,a,m,p,items):
    cost=wrong=good=0
    for (k,j),(target,n),rate in zip(items,ORDER[g][1],prices(g,a),strict=True):
        ok=m[k]+SIZES[j]==target
        cost+=distance(p[k],p[j])*n*rate
        wrong+=20*n*(not ok)
        good+=ok
    return cost,wrong,good


def geometry(g,p,m,mixed):
    yes=[]
    no=[]
    same=0
    for k in 'ABCD':
        if p[k]=='x':
            continue
        i=RING.index(p[k])
        same_site=[j for j in SIZES if p[j]==p[k]]
        near=[j for j in SIZES if p[j] in (RING[i-1],RING[(i+1)%16])]
        group=same_site or near
        if len(group)==1:
            j=group[0]
            expected=CROSS[g][SIZES[j]] if mixed else SIZES[j]
            if m[k]==expected:
                yes.append(k+j)
                same+=int(p[k]==p[j])
            else:
                no.append(k+j)
    return yes,no,same


def verify_seats(openings,rows,states):
    for o,row,r in zip(openings[:len(rows)],rows,states,strict=True):
        check(o['slot']==row['slot']==r['slot'],'number')
        s,g,a=o['seed'],o['g'],o['arm']
        p=o['world']['pos'].copy()
        m=dict(zip('ABCD',Random(s).sample([2,4,7,11],4)))
        check(o['rates']==prices(g,a),'price')
        moved=measured=fee=0
        ship=None
        bad=set(r['bad'])
        for t,cmd in enumerate(row['calls'],1):
            if t in bad:
                continue
            op,*args=cmd
            if op=='rush':
                fee=12*sum(m[k]!=v for k,v in zip(args,ORDER[g][0],strict=True))
            elif op=='cut':
                measured+=4*len(args)
            elif op=='put':
                p.update(zip(args[::2],args[1::2],strict=True))
                moved+=len(args)//2
                check(not set(p.values()).intersection(o['world']['closed']),'closed')
                check(all(n<=2 or site=='x' for site,n in Counter(p.values()).items()),'capacity')
            elif op=='ship':
                ship=args
        check(r['world']==dict(o['world'],pos=p),'final state')
        if ship:
            travel,waste,good=charge(g,a,m,p,ship)
            check((moved,measured,fee,travel,waste,good,moved+measured+fee+travel+waste)==
                  tuple(r[key] for key in ['moved','measure','rush_fee','travel','waste','good','total']),'fee')
        for tag,pos in [('start',o['world']['pos']),('end',p)]:
            for mode in ('direct','mixed'):
                y=geometry(g,pos,m,mode=='mixed')
                check(y==tuple(r[tag][mode][k] for k in ('right','wrong','same_true')),'decoding')
    return len(rows)
