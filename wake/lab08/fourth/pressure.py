"""Exploratory completion-price bounds on empty A and D yards, not new visits.

A read-only planner knows the physics. A quote is strictly dominated. A more
expensive shipment from the same state does not affect future options. All
physical changes, including removals and irreversible splits, remain possible.
"""
from yard import ORDERS, sides, used, stock, new_session, apply, probes, need


def label(p,h):
    a,b,c,d=p
    return 2+abs(a-h)+abs(b-h),6+abs(4+c-h)+abs(4+d-h)


def good(p):
    return all(label(p,h)[0]<label(p,h)[1] for h in (5,9))


def canonical(piles,store):
    # Identical units and exchanging the two columns of either bay do not
    # change legal continuations. Preserve bottom-to-top order inside each pile.
    u,a,b,v,c,d=piles
    return (u,min(a,b),max(a,b),v,min(c,d),max(c,d)),tuple(sorted(store))


def choices(state):
    piles,store=state
    for kind in set(store):
        w,t=kind
        rest=list(store)
        rest.remove(kind)
        if w==2:
            yield canonical(piles,rest+[(1,t)]*2)
        for q in (0,3):
            if w==2 and (piles[q+1] or piles[q+2]):
                continue
            for i in ([q] if w==2 else [q+1,q+2]):
                changed=list(piles)
                changed[i]=piles[i]+(t,)
                yield canonical(changed,rest)
    for i,stack in enumerate(piles):
        if not stack or (i%3==0 and (piles[i+1] or piles[i+2])):
            continue
        changed=list(piles)
        changed[i]=stack[:-1]
        yield canonical(changed,store+((2 if i%3==0 else 1,stack[-1]),))


def levels(state):
    u,a,b,v,c,d=map(sum,state[0])
    return u+a,u+b,v+c,v+d


def height_only(store):
    # Deliberately overpermissive. Check how much a solver that forgets the
    # stock limits and top-of-stack rule might understate the bill.
    volume=sum(w*t for w,t in store)
    delta=set()
    for w,t in store:
        for positions in [(0,),(1,),(2,),(3,)]+([(0,1),(2,3)] if w==2 else []):
            for sign in (1,-1):
                delta.add(tuple(sign*t if i in positions else 0 for i in range(4)))
    def modifications(p):
        for diff in delta:
            a,b,c,d=[p[i]+diff[i] for i in range(4)]
            if min(a,b,c,d)>=0 and a+b+c+d<=volume:
                yield min(a,b),max(a,b),min(c,d),max(c,d)
    return modifications


def bound(store,g,cap,relaxed=False):
    """Exact minima within cap for the chosen model. Keep costs by trips completed."""
    zero=(0,0,0,0) if relaxed else canonical(((),)*6,store)
    step=height_only(store) if relaxed else choices
    current={zero:[0,999,999]}
    table={True:[],False:[]}
    checked=[]
    limit=min(8,cap-6)
    for ops in range(limit+1):
        checked.append(len(current))
        future={}
        for state,paid in current.items():
            p=state if relaxed else levels(state)
            # Closure over zero physical operations includes all consecutive departures.
            for j,h in enumerate(ORDERS[g]):
                cost=paid[j]+min(label(p,h))
                if j<2:
                    paid[j+1]=min(paid[j+1],cost)
                elif cost<=cap:
                    table[good(p)].append((cost,ops,state))
            if ops==limit:
                continue
            # Every future trip costs at least two. Terminal states cannot be edited.
            todo=[i for i in range(3) if paid[i]+1+2*(3-i)<=cap]
            if todo:
                for dst in step(state):
                    nxt=future.setdefault(dst,[999]*3)
                    for i in todo:
                        nxt[i]=min(nxt[i],paid[i]+1)
        current=future
    valid=table[True]+table[False]
    best=min(cost for cost,ops,state in valid)
    winners=sorted((ops,state) for cost,ops,state in valid if cost==best)
    return dict(cap=cap,states_by_ops=checked,minimum=best,
                cheapest_without_R=min((a[0] for a in table[False]),default=None),
                optimal_piles=[dict(ops=n,piles=s[0]) for n,s in winners] if not relaxed else None)


def witness(y,g,achieve):
    """Concrete feasible bills from the actual input, also for the non-R upper bound."""
    t,o=sides(y["seed"])
    x=new_session(y,g)
    commands=[]
    def act(*args):
        commands.append(list(args))
        need(apply(x,list(args))["ok"],"rejected witness")
    def add(a,col,h):
        kind=[2 if col=="跨" else 1,h]
        n=next(n for n in stock(x["yard"]) if x["yard"]["parts"][n]==kind)
        act("摆",n,a,col)
    act("开")
    dock=t
    if g==0:
        for _ in range(3):
            add(t,"跨",2)
        if not achieve:
            for col in "左右":
                add(o,col,4)
    elif g==1:
        for col in "左右":
            for h in [4,3]:
                add(t,col,h)
        if not achieve:
            add(o,"跨",1)
    elif g==2 and achieve:
        for _ in range(3):
            add(t,"跨",1)
        for col in "左右":
            add(t,col,2)
            add(t,col,2)
    elif g==2:
        dock=o
        add(o,"跨",1)
        add(o,"跨",1)
        act("运",o)
        add(o,"跨",1)
    else:
        dock=o
    while len(x["trips"])<3:
        act("运",dock)
    margin=probes(x["yard"])
    need(x["reason"]=="delivered" and (min(margin[::4])>0)==achieve,"wrong witness")
    return dict(calls=commands,paid=x["ops"]+sum(f for a,h,f in x["trips"]),probes=margin)


def pressure(starts,results):
    out={}
    for g in range(4):
        cohort=[(y,r) for y,r in zip(starts,results,strict=True)
                if r["stage"]==g and r["arm"] in ("A","D")]
        need(len(cohort)==3 and all(not used(y) and y["drop"]==0 for y,r in cohort),"nonempty start")
        stores={tuple(sorted(map(tuple,y["parts"].values()))) for y,r in cohort}
        need(len(stores)==1,"inventory not matched")
        store=stores.pop()
        above=[witness(y,g,False) for y,r in cohort]
        below=[witness(y,g,True) for y,r in cohort] if g<3 else []
        alt=above[0]["paid"]
        need(all(w["paid"]==alt for w in above),"unequal feasible cost")
        # To certify the best non-R, exclude every bill strictly below its witness.
        # With no stock, the direct three-trip bill is itself the search cap.
        cap=alt-1 if below else alt
        exact=bound(store,g,cap)
        relaxed=bound(store,g,cap,True)
        if below:
            need(exact["cheapest_without_R"] is None,"cheaper alternative exists")
            need(all(w["paid"]==exact["minimum"] for w in below),"nonoptimal R witness")
        else:
            need(not store and exact["cheapest_without_R"]==alt,"empty yard")
        out["A" if not g else f"D{g}"]=dict(
            slots=[r["slot"] for y,r in cohort],best_R=below[0]["paid"] if below else None,
            best_not_R=alt,exact=exact,relaxed=relaxed,witness_R=below,witness_not_R=above,
            actual=[r["total"] for y,r in cohort],
            below_non_R=sum(r["total"]<alt for y,r in cohort))
    return out


if __name__=="__main__":
    from measurements import readrows, reconstruct, inputs, canonical as encode, BASE
    import json
    raw=readrows("moves.jsonl")
    r,y,_=reconstruct(raw)
    data=pressure(inputs(raw,r,y),r)
    need(encode(data)==encode(json.loads((BASE/"pressure.json").read_text())),"price bound")
    for label_name,test in data.items():
        print(label_name,test["best_R"],test["best_not_R"],test["below_non_R"])
