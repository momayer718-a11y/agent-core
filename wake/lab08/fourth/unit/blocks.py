"""Eight fungible unit blocks. Coordinate order: T-left, T-right, O-left, O-right."""
from itertools import product
from random import Random

MAPS=(8401,8402,8403)
ZERO=(0,0,0,0)


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def schedule():
    keys=list(product(MAPS,"HB",(4,5,6)))
    Random(840518).shuffle(keys)
    return dict(enumerate(keys,1))


def sides(s):
    return "东西" if s==8401 else "西东"


def order(s):
    return "西东" if s==8402 else "东西"


def quotes(p,h):
    a,b,c,d=p
    return 2+abs(h-a)+abs(h-b),6+abs(h-4-c)+abs(h-4-d)


def gaps(p):
    return [o-t for t,o in (quotes(p,h) for h in (5,9))]


def relation(p):
    return min(gaps(p))>0


def change(p,i,step):
    nxt=list(p)
    nxt[i]+=step
    return tuple(nxt) if min(nxt)>=0 and sum(nxt)<=8 else None


def session(seed,h):
    return dict(seed=seed,height=h,p=list(ZERO),open=False,closed=False,reason=None,ops=0,count=0,trips=[])


def apply(x,args):
    need(not x["closed"],"revoked")
    s=x["seed"]
    p=x["p"]
    x["count"]+=1
    ok=False
    value=None
    if not x["open"]:
        if args==["开"]:
            ok=x["open"]=True
    elif args==["停"]:
        x["reason"]="stop"
        ok=True
    elif len(args)==2 and args[0] in ("核","运") and args[1] in ("东","西"):
        if args[0]=="运" or x["ops"]<8:
            ok=True
            value=quotes(p,x["height"])[sides(s).index(args[1])]
            if args[0]=="运":
                x["trips"].append([args[1],value])
                if len(x["trips"])==3:
                    x["reason"]="delivered"
            else:
                x["ops"]+=1
    elif len(args)==3 and args[0] in ("摆","收") and args[1] in ("东","西") and args[2] in ("左","右") and x["ops"]<8:
        pos=sides(s).index(args[1])*2+"左右".index(args[2])
        nxt=change(p,pos,1 if args[0]=="摆" else -1)
        if nxt is not None:
            ok=True
            x["p"]=list(nxt)
            x["ops"]+=1
    if x["count"]==16 and not x["reason"]:
        x["reason"]="limit"
    x["closed"]=bool(x["reason"])
    return dict(ok=ok,value=value)
