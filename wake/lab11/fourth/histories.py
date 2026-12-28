"""Construct the two opposite decisions as physical actions in complete parent/child copies."""
from copy import deepcopy
from collections import Counter
from verify import independent
from lineage import predecessor, lock
from study import diagnose
import world as m


def check(rows, locks, starts, ends, results, policies):
    table=[]
    for policy in policies:
        h=policy["history"]
        if not h:
            continue
        i=policy["slot"]
        seed,gen,arm=m.SLOTS[i]
        j=predecessor(seed,gen)
        tile=h["tile"]
        old=m.goals(seed,gen)[1]
        goals={**m.goals(seed,gen)[0],**old}
        needed=old[tile]
        assert h["was"]==needed and not results[i]["items"][tile]["added"]
        actual=rows[i-1]["calls"]
        assert actual[-2:]==[["go"],["end"]]
        extra=["put",tile,"0",str(1+starts[i]["route"].index(needed))]
        supplemented=actual[:-2]+[extra]+actual[-2:]
        assert len(supplemented)<=m.CAP
        twice,errors,closed=independent(starts[i],supplemented)
        assert closed and errors==rows[i-1]["refused"]
        assert m.where(twice,tile)==needed*2
        actual_lock=next(x for x in locks if x["seed"]==seed and x["generation"]==gen)
        alternatives=[]
        for witness in h["witnesses"]:
            parent_actions=deepcopy(rows[j-1]["calls"])
            pos=witness["move"]-1
            assert parent_actions[pos][:3]==["put",tile,"0"]
            parent_actions[pos][3]=witness["to"]
            altered,fail,done=m.run(starts[j],parent_actions)
            other,errors,closed=independent(starts[j],parent_actions)
            assert other==altered[-1] and errors==fail==rows[j-1]["refused"] and closed and done
            assert m.surface(other)==m.surface(ends[j])
            # The scoring-dependent targeting rule would NOT generally choose the
            # same damage for a failed parent. Freeze the observed damage explicitly.
            if arm in "SD":
                child=m.remove(other,actual_lock[arm])
            elif arm in "FW":
                child=m.final_arm(seed,other,arm)
            else:
                assert arm=="I"
                child=deepcopy(other)
            assert child["places"]==starts[i]["places"] and child["route"]==starts[i]["route"]
            outcomes={}
            for key,ops in (("leave",actual),("send",supplemented)):
                first,denied,closed=m.run(starts[i],ops)
                second,bad,completed=m.run(child,ops)
                assert closed and completed and denied==bad
                assert [w["places"] for w in first]==[w["places"] for w in second]
                assert all(m.where(second[-1],t)==dest for t,dest in goals.items() if t!=tile)
                outcomes[key]=m.outcome(second[-1],tile,needed)
            assert outcomes["leave"]==witness["alternate_result"]
            if witness["to"]=="bin":
                assert outcomes==dict(leave="missing",send="correct")
            else:
                assert outcomes==dict(leave="wrong",send="extra")
            alternatives.append(dict(to=witness["to"],**outcomes))
        assert len(alternatives)==3
        table.append(dict(slot=i,parent=j,tile=tile,repair_steps=len(supplemented),
                          original=dict(leave=m.outcome(ends[i],tile,needed),
                                        send=m.outcome(twice,tile,needed)),
                          alternatives=alternatives))
    return table
