"""Can equal visible starts also occur if we rerun the entire adaptive rule?"""
from copy import deepcopy
from collections import Counter
from verify import independent
from lineage import lock
from study import diagnose
import world as m


def replay_parent(j,seed,gen,arm,start,ops):
    tr,bad,closed=m.run(start,ops)
    end,err,done=independent(start,ops)
    assert not err and not bad and closed and done and end==tr[-1]
    rating=diagnose(j,ops,tr,bad)
    plan,arms=lock(seed,gen,end,rating)
    assert not rating["fresh_ok"] and not rating["eligible"]
    if gen<5:
        assert plan["rule"]=="no_candidate" and plan["D"]==plan["S"]==""
    return end,arms[arm]


def alternatives(rows,locks,starts,ends,results,policies):
    index={(p["seed"],p["generation"]):p for p in locks}
    records=[]
    for item in policies:
        h=item["history"]
        if not h:
            continue
        i=item["slot"]
        seed,gen,arm=m.SLOTS[i]
        plan=index[seed,gen]
        j=plan["parent"]
        tile=h["tile"]
        child=starts[i]
        goal=m.goals(seed,gen)[1][tile]
        add=["put",tile,"0",str(1+child["route"].index(goal))]
        actual=rows[i-1]["calls"]
        for witness in h["witnesses"]:
            ops=deepcopy(rows[j-1]["calls"])
            ops[witness["move"]-1][-1]=witness["to"]
            parent,new_start=replay_parent(j,seed,gen,arm,starts[j],ops)
            assert m.surface(parent)==m.surface(ends[j])
            direct=m.surface(child)==m.surface(new_start)
            more=[]
            if not direct:
                # Feasible but deliberately contrived. The missing paper can also
                # have gone into ordinary waste. Never apply this to a real seat.
                assert arm in "SD" and len(plan[arm])==1 and ops[-1]==["end"]
                paper=plan[arm]
                for where,pile in parent["places"].items():
                    more.extend([["put",paper,where,"bin"] for x in pile if x==paper])
                assert len(more)==3
                ops=ops[:-1]+more+[ops[-1]]
                parent,new_start=replay_parent(j,seed,gen,arm,starts[j],ops)
            assert len(ops)<=m.CAP and new_start["route"]==child["route"]
            assert m.surface(child)==m.surface(new_start)
            assert m.where(new_start,tile)==witness["alternate"]
            for send,trial in enumerate((actual,actual[:-2]+[add]+actual[-2:])):
                together=[]
                for board in (child,new_start):
                    tr,err,closed=m.run(board,trial)
                    end,bad,done=independent(board,trial)
                    assert closed and done and end==tr[-1] and err==bad==rows[i-1]["refused"]
                    together.append([m.surface(x) for x in tr])
                assert together[0]==together[1]
                expected=("missing","correct") if witness["to"]=="bin" else ("wrong","extra")
                assert m.outcome(end,tile,goal)==expected[send]
            records.append(dict(slot=i,parent=j,arm=arm,to=witness["to"],direct=direct,
                                extra_paper_moves=more,parent_cost=len(ops)))
    return records
