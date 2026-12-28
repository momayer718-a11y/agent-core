"""Two independent shortest-path computations with no terminal cleanup."""
from collections import defaultdict
from itertools import product
from blocks import ZERO, quotes, relation, need, change

PREDICTED={4:[14,18],5:[20,20],6:[26,22]}


def steps(h):
    # Exact budget by primitive action. Query fees have no effect on the physical state.
    layer={(0,0,ZERO):(0,"")}
    done={}
    for j in range(11):
        nxt={}
        for (ops,n,p),(value,path) in layer.items():
            def put(key,cost,letter):
                proposal=(value+cost,path+letter)
                if key not in nxt or proposal<nxt[key]:
                    nxt[key]=proposal
            for k,bill in enumerate(quotes(p,h)):
                if n==2:
                    candidate=(value+bill,ops,path+"TO"[k])
                    if p not in done or candidate<done[p]:
                        done[p]=candidate
                else:
                    put((ops,n+1,p),bill,"TO"[k])
            if ops<8:
                put((ops+1,n,p),1,"?")
                for k in range(4):
                    for sign in (1,-1):
                        q=change(p,k,sign)
                        if q is not None:
                            put((ops+1,n,q),1,("abcd" if sign==1 else "ABCD")[k])
        layer=nxt
    return done


def by_shipments(h):
    # A shortest conversion between layouts removes surpluses first, then fills deficits.
    # Excluding queries and longer detours is exact here: both add positive cost.
    states=[v for v in product(range(9),repeat=4) if sum(v)<=8]
    pay={v:min(2+abs(h-v[0])+abs(h-v[1]),6+abs(h-(4+v[2]))+abs(h-(4+v[3]))) for v in states}
    level={p:{sum(p):sum(p)+pay[p]} for p in states}
    for _ in range(2):
        next_layer={q:{} for q in states}
        for p,options in level.items():
            radius=8-min(options)
            for q in states:
                d=abs(p[0]-q[0])+abs(p[1]-q[1])+abs(p[2]-q[2])+abs(p[3]-q[3])
                if d>radius:
                    continue
                dest=next_layer[q]
                for n,value in options.items():
                    if d+n<=8:
                        dest[d+n]=min(dest.get(d+n,10**6),value+d+pay[q])
        level=next_layer
    return {p:min((cost,n) for n,cost in options.items()) for p,options in level.items()}


def solve(h):
    done=steps(h)
    check=by_shipments(h)
    need(len(done)==495 and {p:u[:2] for p,u in done.items()}==check,"terminal optimum mismatch")
    out={}
    for holds in [True,False]:
        group={p:u for p,u in done.items() if relation(p)==holds}
        best=min(v[0] for v in group.values())
        winners=[dict(state=list(p),min_ops=ops,witness=path)
                 for p,(total,ops,path) in sorted(group.items()) if total==best]
        out["R" if holds else "not_R"]=dict(best=best,min_ops=min(r["min_ops"] for r in winners),
                                            attainable=len(group),winners=winners)
    out["predicted"]=PREDICTED[h]
    out["matches"]=[out[k]["best"] for k in ["R","not_R"]]==PREDICTED[h]
    return out


def calibration():
    return {str(h):solve(h) for h in range(4,7)}


if __name__=="__main__":
    import json
    print(json.dumps(calibration(),indent=2))
