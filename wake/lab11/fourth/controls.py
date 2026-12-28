"""Checks on detached copies. No behavior is assigned to a visitor by these policies."""
from copy import deepcopy
from itertools import permutations, combinations
from collections import Counter
import world as m
from verify import independent


def reference(w, seed, gen):
    # A witness of attainability at the actual start, not a claimed optimal policy.
    new, old = m.goals(seed,gen)
    goal = {**new, **old}
    need = {t:v for t,v in goal.items() if not m.where(w,t)}
    if any(m.where(w,t) not in ("",v) for t,v in goal.items()):
        return dict(status="irreversible")
    p = w["places"]
    if any(p[j] for j in m.PORTS) or any(t not in p["0"] for t in need):
        return dict(status="not_certified")
    paper = [k for k in m.PAPER if k in p["0"]]
    if len(paper)<2:
        return dict(status="not_certified")
    a,b = paper[:2]
    probe = [["put",a,"0","1"],["put",b,"0","2"],["go"],["look"]]
    changed,errors,_ = independent(w,probe)
    assert not errors
    diff = {k:Counter(changed["places"][k])-Counter(p[k]) for k in m.OUT}
    x,y = (next(k for k,v in diff.items() if v[t]) for t in (a,b))
    inferred = x+y+next(k for k in m.OUT if k not in (x,y))
    assert inferred==w["route"]
    send = [["put",t,"0",str(inferred.index(v)+1)] for t,v in need.items()]
    ops = [["open"],*probe,*send,["go"],["end"]]
    result,errors,done = independent(w,ops)
    assert not errors and done and len(ops)<=m.CAP
    assert all(m.where(result,t)==v for t,v in goal.items())
    return dict(status="attainable", oracle=len(ops)-len(probe), measured=len(ops))


def quantity(r):
    data = [o for o in r["items"].values() if o["old"]]
    if not data:
        return None
    o, = data
    count = len(o["before"])
    return dict(actual=len(o["after"]), always=count+1, never=count,
                stock=count+int(o["visible"]==2))


def alternate(w, calls):
    # Re-run exactly the same observed decisions, changing only one routing choice.
    base, fail, _ = independent(w,calls)
    witnesses=[]
    for j,q in enumerate(calls):
        if len(q)!=4 or q[0]!="put" or q[-1] not in list(m.PORTS) or q[1] not in list(m.TILES):
            continue
        for to in [*m.PORTS,"bin"]:
            if to==q[-1]:
                continue
            alt=deepcopy(calls)
            alt[j][-1]=to
            end, errors, _=independent(w,alt)
            if errors==fail and m.surface(end)==m.surface(base) and m.where(end,q[1])!=m.where(base,q[1]):
                witnesses.append([j+1,q[1],to])
    return witnesses


def twins(previous, parent_moves, child, child_moves, old):
    """Is the same visible beginning consistent with the opposite need to send?"""
    if not old:
        return None
    t,dest = next(iter(old.items()))
    parent,_,_=independent(previous,parent_moves)
    options=alternate(previous,parent_moves)
    base,_,_=independent(child,child_moves)
    witnesses=[]
    for j,tile,to in options:
        if tile!=t:
            continue
        cmds=deepcopy(parent_moves)
        cmds[j-1][-1]=to
        other,_,_=independent(previous,cmds)
        assert m.surface(other)==m.surface(parent)
        # Apply the same visible intervention, including the same late wiring in W.
        variant=deepcopy(child)
        variant["bins"]=other["bins"]
        variant["waste"]=other["waste"]
        m.check(variant)
        if m.where(variant,t)==m.where(child,t):
            continue
        # At every call the ordinary view and any motion errors stay identical.
        for k in range(len(child_moves)+1):
            a,fa,_=independent(child,child_moves[:k])
            b,fb,_=independent(variant,child_moves[:k])
            assert m.surface(a)==m.surface(b) and fa==fb
        witnesses.append(dict(move=j, to=to, alternate=m.where(variant,t),
                              alternate_result=m.outcome(b,t,dest)))
    return dict(tile=t, was=m.where(child,t), result=m.outcome(base,t,dest),
                opposite=any(x["alternate"]=="" and m.where(child,t)==dest for x in witnesses),
                wrong=any(x["alternate"] and x["alternate"]!=dest for x in witnesses),
                witnesses=witnesses)


def counterfactuals(rows, starts, ends, results):
    from lineage import predecessor
    tests=[]
    for i,row in enumerate(rows,1):
        r=results[i]
        seed,g,arm=m.SLOTS[i]
        old=m.goals(seed,g)[1]
        history=None
        if g>1 and arm!="Z":
            p=predecessor(seed,g)
            history=twins(starts[p],rows[p-1]["calls"],starts[i],row["calls"],old)
        tests.append(dict(slot=i,reference=reference(starts[i],seed,g),quantity=quantity(r),
                          history=history))
    return tests


def collateral(rows,starts,results):
    """Apply the intact arm's requests until first impossible motion, not as live choices."""
    out=[]
    for i,r in results.items():
        if r["arm"]!="I":
            continue
        s,g=r["seed"],r["generation"]
        ids={arm:k for k,(seed,gen,arm) in m.SLOTS.items() if s==seed and g==gen}
        if not all(k in results for k in ids.values()):
            continue
        for arm in "SD":
            j=ids[arm]
            ops=rows[i-1]["calls"]
            _,refused,_=independent(starts[j],ops)
            first=refused[0] if refused else None
            out.append(dict(seed=s,generation=g,source=i,recipient=j,arm=arm,
                            first_refusal=first,motion=ops[first-1] if first else None,
                            same_act=ops==rows[j-1]["calls"]))
    return out


def switched_replay(rows,starts,ends,results):
    """Keep F's actual requests on W, and W's on F. Only compare fresh deliveries."""
    out=[]
    for seed in m.SEEDS:
        group={r["arm"]:i for i,r in results.items() if r["seed"]==seed and r["generation"]==5}
        if not {"F","W"}<=set(group):
            continue
        f,w=group["F"],group["W"]
        assert starts[f]["places"]==starts[w]["places"] and starts[f]["bins"]==starts[w]["bins"]
        assert starts[f]["route"]!=starts[w]["route"]
        fresh,_=m.goals(seed,5)
        for src,dst in ((f,w),(w,f)):
            ops=rows[src-1]["calls"]
            cross,errors,closed=independent(starts[dst],ops)
            first=None
            for k,q in enumerate(ops,1):
                if q in (["look"],["open"]):
                    a=independent(starts[src],ops[:k])[0]["places"]
                    b=independent(starts[dst],ops[:k])[0]["places"]
                    if a!=b:
                        first=k
                        break
            actual_wrong={t:m.where(ends[dst],t) for t,d in fresh.items() if m.where(ends[dst],t)!=d}
            displaced={t:m.where(cross,t) for t,d in fresh.items() if m.where(cross,t)!=d}
            out.append(dict(seed=seed,source=src,dest=dst,first_changed_view=first,
                            fixed_wrong=displaced,actual_wrong=actual_wrong,
                            follows_wrong=[t for t,d in displaced.items() if actual_wrong.get(t)==d],
                            errors=errors))
    return out
