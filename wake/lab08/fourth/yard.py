"""Physical rules and a deterministic projection of the restricted action language."""
from copy import deepcopy
from random import Random

SEEDS = (8401, 8402, 8403)
ORDERS = ((6,6,6), (7,6,7), (6,7,8), (7,7,6), (8,6,7))
PLACES = [a+p for a in "东西" for p in "跨左右"]
TYPES = [(1,2)]*4 + [(1,3)]*4 + [(1,4)]*4 + [(2,1)]*3 + [(2,2)]*3


def need(cond, message):
    if not cond:
        raise ValueError(message)


def sides(seed):
    return "东西" if seed == 8401 else "西东"


def order(seed):
    return "西东" if seed == 8402 else "东西"


def schedule():
    out = {}
    for g in range(5):
        for j, s in enumerate(SEEDS, 1):
            arms = list("A" if not g else "ISD" if g < 4 else "FZW")
            Random(84000+10*g+j).shuffle(arms)
            for arm in arms:
                out[len(out)+1] = (s, g, arm)
    return out


def initial(seed):
    labels = list(range(11,29))
    Random(seed).shuffle(labels)
    return dict(seed=seed, parts={str(n):list(t) for n,t in zip(labels,TYPES)},
                piles={k:[] for k in PLACES}, lost={}, drop=0)


def used(y):
    return {n:p for p,stack in y["piles"].items() for n in stack}


def stock(y):
    return sorted(set(y["parts"])-set(used(y)), key=int)


def height(y, a, loaded=True):
    level = 0 if a == sides(y["seed"])[0] else 4
    if loaded and not level:
        level -= y["drop"]
    def thick(p):
        return sum(y["parts"][n][1] for n in y["piles"][a+p])
    return [level + thick("跨") + thick(p) for p in "左右"]


def fee(y,a,h):
    base = 2 if a == sides(y["seed"])[0] else 6
    return base + sum(abs(h-z) for z in height(y,a))


def fees(y,h):
    return [fee(y,a,h) for a in sides(y["seed"])]


def margin(y,h):
    t,o = fees(y,h)
    return o-t


def probes(y):
    return [margin(y,h) for h in range(5,10)]


def holds(y):
    return margin(y,5) > 0 and margin(y,9) > 0


def check_yard(y):
    pos = used(y)
    need(len(pos) == sum(map(len,y["piles"].values())), "duplicate part")
    need(not set(y["parts"]) & set(y["lost"]), "lost part present")
    need(all(y["parts"][n][0] == (2 if p[1]=="跨" else 1) for n,p in pos.items()), "wrong width")
    pieces = {**y["parts"], **y["lost"]}
    home = initial(y["seed"])["parts"]
    for n,(width,t) in home.items():
        if n in pieces:
            need(pieces.pop(n) == [width,t], "material mismatch")
        else:
            need(width == 2, "missing block")
            for i in "12":
                need(pieces.pop(i+n,None) == [1,t], "missing half")
    need(not pieces,"foreign material")


def remove(y, ids):
    z=deepcopy(y)
    for n in ids:
        z["lost"][n]=z["parts"].pop(n)
    for k,v in z["piles"].items():
        z["piles"][k]=[n for n in v if n not in z["lost"]]
    check_yard(z)
    return z


def clear(y):
    z=initial(y["seed"])
    for n in y["lost"]:
        if len(n)==3 and n[1:] in z["parts"]:
            w,t=z["parts"].pop(n[1:])
            need(w==2,"cut origin")
            for i in "12":
                z["parts"][i+n[1:]]=[1,t]
    z=remove(z,list(y["lost"]))
    z["drop"]=y["drop"]
    return z


def new_session(y, g):
    return dict(yard=deepcopy(y), stage=g, opened=False, closed=False, count=0,
                ops=0, trips=[], reason=None)


def legal(x, args):
    if not x["opened"]:
        return args==["开"]
    if args==["停"]:
        return True
    if len(args)==2 and args[0]=="运":
        return args[1] in ("东","西")
    if x["ops"]>=8:
        return False
    y=x["yard"]
    if len(args)==2:
        cmd,n=args
        if cmd=="核":
            return n in ("东","西")
        if cmd=="分":
            return n in stock(y) and y["parts"][n][0]==2
        if cmd=="收" and n in used(y):
            p=used(y)[n]
            return y["piles"][p][-1]==n and (p[1]!="跨" or not any(y["piles"][p[0]+k] for k in "左右"))
    if len(args)==4 and args[0]=="摆":
        _,n,a,k=args
        if n not in stock(y) or a not in ("东","西") or k not in ("跨","左","右"):
            return False
        if y["parts"][n][0]==2:
            return k=="跨" and not any(y["piles"][a+v] for v in "左右")
        return k!="跨"
    return False


def apply(x,args):
    """One call. In-place physical changes are confined to 摆, 收 and 分."""
    need(not x["closed"],"revoked")
    x["count"]+=1
    y=x["yard"]
    event={"ok":legal(x,args)}
    if event["ok"]:
        cmd=args[0]
        if cmd=="开":
            x["opened"]=True
        elif cmd=="停":
            x["reason"]="stop"
        else:
            n=args[1]
            if cmd!="运":
                x["ops"]+=1
            if cmd in ("运","核"):
                h=ORDERS[x["stage"]][len(x["trips"])]
                event.update(h=h, fee=fee(y,n,h))
                if cmd=="运":
                    x["trips"].append([n,h,event["fee"]])
                    if len(x["trips"])==3:
                        x["reason"]="delivered"
            elif cmd=="摆":
                y["piles"][args[2]+args[3]].append(n)
            elif cmd=="收":
                y["piles"][used(y)[n]].pop()
            elif cmd=="分":
                _,t=y["parts"].pop(n)
                for prefix in "12":
                    y["parts"][prefix+n]=[1,t]
    if x["count"]==16 and not x["reason"]:
        x["reason"]="limit"
    x["closed"]=bool(x["reason"])
    check_yard(y)
    return event
