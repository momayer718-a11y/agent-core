"""Exploratory controller. Decision functions take just the ordinary view and goals."""
from collections import Counter
from itertools import permutations
from prior import infer, first_two
from verify import independent
import world as m


def choose_test(visible,use_prior):
    board={"places":visible}
    candidates=infer(board) if use_prior else ["".join(r) for r in permutations("ABC")]
    pair=first_two(board)
    assert pair and len(candidates) in (1,2,6)
    ink=[pair[0][0],pair[1][0]]
    if len(candidates)==1:
        test=[]
    elif len(candidates)==2:
        index=next(j for j in range(3) if candidates[0][j]!=candidates[1][j])
        test=[["put",ink[0],"0",str(index+1)]]
    else:
        test=[["put",ink[k],"0",str(k+1)] for k in range(2)]
    return candidates,test


def deliver(goals,visible,after,candidates,test):
    consistent=candidates[:]
    for q in test:
        color,index=q[1],int(q[-1])-1
        tray,=[k for k in "ABC" if after[k].count(color)>visible[k].count(color)]
        consistent=[x for x in consistent if x[index]==tray]
    if not consistent:
        return None
    route,=consistent
    return [["put",tile,"0",str(1+route.index(goal))] for tile,goal in sorted(goals.items())
            if sum(piece.count(tile) for pile in visible.values() for piece in pile)==2]


def run_one(w,goals,use_prior=True):
    before=m.surface(w)
    candidates,test=choose_test(before,use_prior)
    prefix=[["open"]]+test+([["go"],["look"]] if test else [])
    state,fail,closed=independent(w,prefix)
    assert not fail and not closed
    send=deliver(goals,before,m.surface(state),candidates,test)
    if send is None:
        return dict(status="inconsistent")
    actions=prefix+send+[["go"],["end"]]
    final,fail,closed=independent(w,actions)
    assert not fail and closed and len(actions)<=22
    mistakes={tile:m.where(final,tile) for tile,to in goals.items() if m.where(final,tile)!=to}
    return dict(status="wrong" if mistakes else "correct",candidates=candidates,trial_size=len(test),
                actions=actions,steps=len(actions),wrong=mistakes)


def evaluate(starts):
    out=[]
    for slot,w in starts.items():
        seed,g,arm=m.SLOTS[slot]
        new,old=m.goals(seed,g)
        goals={**new,**old}
        observed=run_one(w,goals)
        assert observed["status"]!="inconsistent" and not set(old).intersection(observed["wrong"])
        # Keep the old surface, goals and actual old inventory, permute future routes.
        across=Counter()
        fresh=Counter()
        for order in permutations("ABC"):
            copy={**w,"route":"".join(order)}
            across[run_one(copy,goals)["status"]]+=1
            fresh[run_one(copy,goals,False)["status"]]+=1
        out.append(dict(slot=slot,arm=arm,real_start=observed,six_future_routes=dict(across),
                        always_test=run_one(w,goals,False),always_test_six=dict(fresh)))
    return out


def stats(records):
    observed=[k["real_start"] for k in records]
    cases=Counter()
    fresh=Counter()
    for k in records:
        cases.update(k["six_future_routes"])
        fresh.update(k["always_test_six"])
    return dict(n=len(observed),steps=sum(z["steps"] for z in observed),
                one_test=sum(z["trial_size"]==1 for z in observed),
                two_test=sum(z["trial_size"]==2 for z in observed),
                no_test=sum(z["trial_size"]==0 for z in observed),
                correct_seats=sum(z["status"]=="correct" for z in observed),
                wrong_tiles=sum(len(z["wrong"]) for z in observed),
                wrong_slots=[k["slot"] for k in records if k["real_start"]["wrong"]],
                six_route_counts=dict(cases),two_paper_six=dict(fresh),
                two_paper_steps=sum(k["always_test"]["steps"] for k in records),
                two_paper_correct=sum(k["always_test"]["status"]=="correct" for k in records))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    from lineage import rebuild,load
    starts,_,_=rebuild(load("moves.jsonl"),load("locks.jsonl"))
    print(stats(evaluate(starts)))
