"""A two-chute loading table. Only the inlet sees the transmission."""
from functools import cache
from itertools import product

A,B = 0,1
OFF = -1
FLAGS = (1,2)
START = (0,0,A,0)
SIGNS = tuple(product((1,-1),repeat=2))
WORDS = ('empty','A','B','AB')


def csv(header,rows):
    return header+'\n'+''.join(','.join(map(str,r))+'\n' for r in rows)


def text(values):
    return ' '.join(map(str,values))


def selected(z):
    i = z[2]
    return i if z[i] else OFF


def role(z,drive):
    return 'none' if selected(z)==OFF else ('shaft' if selected(z)==drive else 'street')


def shift(z,block=False,k=3):
    return -1 if not block and z[3]>=k else 1


def inlet(order,source,mount,shaft,street=1):
    def pulse(i):
        if not order & FLAGS[i]:
            return 0
        return mount[i]*(shaft if i==source else street)
    return pulse(A),pulse(B)


@cache
def contact(z,cam,pulses,cap=3,k=3):
    # Signed impacts are measured upstream of the plate. The two rods
    # respond even when the entire load falls into the counterweight.
    a,b,h,w = z
    p,q = pulses
    u,v = p*cam,q*cam
    got = 0
    if h==A and a*u>0:
        got = 1
    if h==B and b*v>0:
        got = 2
    fallen = int(bool(p))+int(bool(q))-int(bool(got))
    x = max(-cap,min(cap,a+u))
    y = max(-cap,min(cap,b+v))
    if abs(x)!=abs(y):
        h = A if abs(x)>abs(y) else B
    return (x,y,h,min(k,w+fallen)),got


@cache
def step(z,order,source,mount,block):
    face = shift(z,block)
    pulses = inlet(order,source,mount,face)
    nxt,got = contact(z,face,pulses)
    return nxt,got,pulses


def difference(left,right):
    return sum(f for f,u,v in zip(FLAGS,left,right) if u!=v)


def votes(z,actual):
    site = selected(z)
    choice = 0 if site==OFF else FLAGS[site]
    tp = (choice & actual).bit_count()
    fp = (choice & ~actual).bit_count()
    fn = (actual & ~choice).bit_count()
    return tp,fp,fn,2-tp-fp-fn


def compare(outer,fixed,present,drive):
    p,q = votes(outer,present),votes(fixed,present)
    yes,no = p[0],q[0]
    return (1,int(bool(present)),*p,*q,yes*no,yes*(1-no),(1-yes)*no,(1-yes)*(1-no),
            int(selected(outer)==drive),int(selected(fixed)==drive),
            int(selected(outer)==OFF),int(selected(fixed)==OFF))


METRICS = ('worlds,affected,tp,fp,fn,tn,clamp_tp,clamp_fp,clamp_fn,clamp_tn,both,'
           'live_only,clamp_only,neither,on_shaft,clamp_on_shaft,idle,clamp_idle')


def add(table,key,vec,n):
    cell = table.setdefault(key,[0]*len(vec))
    for j,x in enumerate(vec):
        cell[j] += x*n


def table(head,entries):
    return csv(head,[(*k,*v) for k,v in sorted(entries.items())])
