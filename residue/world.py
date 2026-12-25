"""Same price and seventeen identical visible fruit, one movement across a line."""
from functools import lru_cache
import json
import random
from loam import world as source, book, check
from loam.surface import require

VERSION='residue-v1'
MODELS=source.MODELS
BLOCKS=24
ARMS='VN'
TOTAL=BLOCKS*len(ARMS)
LABEL={'V':'保留最后一颗','N':'目标行列不再有果'}
# Seed, preceding generation, axis, missing line, observer intervention.
CASES=((15,3,'y',8,'y==3 or 3<y<6 and x<4 or y==9'),
       (10,2,'x',4,'x<4 and(x!=2 or y%3==0)and(x or y%7<3)and y!=8'),
       (0,1,'x',2,'x<5 and y<9 and x!=2'))
ROOTS=tuple(source.key(s,t,'P' if t else 'F') for s,g,*_ in CASES for t in range(g+1))


def key(s,arm):
    return f'{s+1:02}-{arm}'


def schedule():
    pos=0
    for group,(old,g,*_) in enumerate(CASES):
        models=[]
        for j in (0,1):
            z=list(MODELS)
            random.Random(f'{VERSION}.models.{group}.{j}').shuffle(z)
            if j==0 and group<2:
                model,cost=source.actors(old,g+1)
                require(cost==0,'changed price')
                i=z.index(model)
                z[0],z[i]=z[i],z[0]
            models.extend(z)
        cases=[(s,a) for s in range(8*group,8*group+8) for a in ARMS]
        random.Random(f'{VERSION}.order.{group}').shuffle(cases)
        for s,a in cases:
            yield dict(id=key(s,a),seed=s,arm=a,cost=0,pos=pos,model=models[s%8])
            pos+=1


@lru_cache(None)
def records():
    h={}
    for k in ROOTS:
        text=book.path(k).read_text()
        info=json.loads(text.split('```json\n')[-1].split('\n```')[0])
        h[k]=book.derive(k,info,h)
        require(book.render(h[k])==text,'changed source')
    return h


def axis(i, dim):
    return i%10 if dim=='x' else i//10


@lru_cache(None)
def inputs(group):
    old,g,dim,x,expr=CASES[group]
    prior=source.key(old,g,'P')
    h=records()
    f=set(h[source.key(old,0,'F')]['answer']['picks'])
    v=set(h[prior]['answer']['picks'])
    n=set(check.independent(expr,h[prior]['view'])['picks'])
    line={i for i in range(100) if axis(i,dim)==x}
    require(line<=f and v<=f and n==v-line and n!=v and 18<=len(n)<len(v)<=50,
            'unexpected observed masks')
    require(len(f)==50 and len({axis(i,dim) for i in f})==5,'not five lines')
    return tuple(map(frozenset,(f,v,n,line)))


def order(group,j):
    if j<0:
        old,g,*_=CASES[group]
        require(group<2 and j==-1,'not an original weather')
        return source.rain(old,g+1)
    return random.Random(f'{VERSION}.rain.{group}.{j}').sample(range(100),100)


@lru_cache(None)
def weather(group):
    f,v,n,line=inputs(group)
    dim=CASES[group][2]
    labels={axis(i,dim) for i in f}
    data=[]
    for j in range(-int(group<2),10000):
        rain=order(group,j)
        a=frozenset([i for i in rain if i in v][:18])
        b=frozenset([i for i in rain if i in n][:18])
        if (len(a&line)!=1 or {axis(i,dim) for i in a}!=labels or len(a&b)!=17 or b&line or
                any(a==y or b==z for _,y,z in data)):
            continue
        data.append((j,a,b))
        if len(data)==8:
            break
    require(len(data)==8,'insufficient weather')
    if group<2:
        j,a,b=data[0]
        lost,added=((83,93),(44,21))[group]
        require(j==-1 and a-b=={lost} and b-a=={added},'different original pair')
    return tuple(data)


def pair(s):
    require(0<=s<BLOCKS,'no such weather')
    return weather(s//8)[s%8]


def check_field(c):
    s,arm=c['seed'],c['arm']
    require(c['cost']==0 and arm in ARMS,'different treatment')
    group=s//8
    f,v,n,line=inputs(group)
    j,a,b=pair(s)
    ranks={i:idx for idx,i in enumerate(order(group,j))}
    crop=sorted(sorted(v if arm=='V' else n,key=ranks.get)[:18])
    require(set(crop)==(a if arm=='V' else b) and len(crop)==18 and
            not (set(crop)-f) and len(set(crop)&line)==int(arm=='V'),'wrong stimulus')
    return dict(cost=0,fruit=crop)
