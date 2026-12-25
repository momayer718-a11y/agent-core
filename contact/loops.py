"""Closed, finite *replay*, distinct from live participants. See LOOP.md."""
from collections import Counter
from itertools import permutations, product
from pathlib import Path
import json
import sys

from . import metrics, world
from .port import valid

P = tuple(world.PLATES)
PERMS = list(permutations(P))
STARTS = ('T','F','M')


def bits(items):
    return sum(1 << j for j in set(items))


def members(mask):
    return tuple(j for j in P if mask & (1 << j))


def transmit(word, inputs, threshold=world.THRESHOLD):
    return bits(j for j, plate in enumerate(inputs) if (word & plate).bit_count() >= threshold)


def spread(active, reach):
    destinations=0
    for j in members(active):
        destinations |= reach[j]
    return destinations


def canonical(history):
    return min(tuple(history[j:]+history[:j]) for j in range(len(history)))


def orbit(initial, to_d, to_a, cooling=False):
    """A state is just A, or A plus D's last activity if cooling is enabled."""
    a=initial
    previous=0
    at={}
    path=[]
    while (a,previous) not in at:
        at[a,previous]=len(path)
        d=spread(a,to_d)
        if cooling:
            d &= ~previous
        path.append((a,d))
        following=spread(d,to_a)
        if cooling:
            following &= ~a
        previous=d if cooling else 0
        a=following
    n=at[a,previous]
    valid(len(path) <= (256 if cooling else 16),'unexpected state')
    return tuple(path[:n]), canonical(path[n:])


def emitted(cycle, outputs):
    return {outputs[s][j] for pair in cycle for s in (0,1) for j in members(pair[s])
            if outputs[s][j] != 0}


def material(old, data, records, i, kind):
    plates=[[bits(m) for m in world.marks(data,i,g)] for g in 'AD']
    pulses={label:bits(old[i][label]) for label in STARTS}
    outputs=[]
    for role in 'BC':
        row=[]
        for j in P:
            if kind=='fixed_actions':
                burst=world.contacts(i,role,data[role,i,j])
            else:
                valid(kind=='tools','replay kind')
                view,_=world.setup(old,data,(role,i,j))
                ids=world.order(i,role)
                burst={ids[n-1] for n in view['slot'] or []}
            row.append(bits(burst))
        outputs.append(row)
    return plates,pulses,outputs


def wiring(plates,outputs,threshold=world.THRESHOLD):
    return [tuple(transmit(word,plates[1-s],threshold) for word in outputs[s]) for s in (0,1)]


def positive_cycle(cycle):
    return any(a or b for a,b in cycle)


def evaluate(first,signals,outputs,links,cooling,detail=False):
    counts=Counter()
    trajectories={}
    for k,signal in signals.items():
        start=transmit(signal,first)
        tail,period=orbit(start,*links,cooling)
        active=positive_cycle(period)
        # Equal phase rotations are already reduced to a canonical order.
        retained=signal in emitted(period,outputs)
        counts[k+' live']=int(active)
        counts[k+' restored']=int(retained)
        counts['active']+=active
        counts['restored']+=retained
        trajectories[k]=(tail,period)
    groups={p for t,p in trajectories.values()}
    counts['distinct']=len(groups)
    counts['distinct_active']=sum(positive_cycle(p) for p in groups)
    counts['all_same']=len(groups)==1
    counts['one_or_more_active']=any(positive_cycle(p) for p in groups)
    if detail:
        return dict(counts),{k:{'before':t,'period':p} for k,(t,p) in trajectories.items()}
    return counts


def inspect(old,data,records,kind,cooling):
    totals=Counter()
    shuffled=Counter()
    starts=Counter()
    state_counts=Counter()
    examples=[]
    for i in world.ISLES:
        inp,patterns,outputs=material(old,data,records,i,kind)
        link=wiring(inp,outputs)
        per_island,detail=evaluate(inp[0],patterns,outputs,link,cooling,True)
        totals.update(per_island)
        starts['distinct_old']+=len(set(patterns.values()))
        starts['distinct_received']+=len({transmit(p,inp[0]) for p in patterns.values()})
        starts['any_initial']+=sum(bool(transmit(p,inp[0])) for p in patterns.values())
        for k,signal in patterns.items():
            starts[k+' awake']+=bool(transmit(signal,inp[0]))
        all_states=[orbit(a,*link,cooling) for a in range(16)]
        cycles={period for tail,period in all_states if positive_cycle(period)}
        state_counts['reachable_from_any_nonempty']+=int(bool(cycles))
        state_counts['periodic_classes']+=len(cycles)
        state_counts['periodic_starts']+=sum(positive_cycle(p) for t,p in all_states)
        state_counts['slowest_repeat']=max(state_counts['slowest_repeat'],
                                           max(len(t)+len(p) for t,p in all_states))
        examples.append(dict(island=i+1,detail=detail,counts=per_island,
                             periods=sorted(len(p) for p in cycles)))
        for left,right in product(PERMS,repeat=2):
            rearranged=[[row[j] for j in indices] for row,indices in zip(outputs,(left,right),strict=True)]
            rearranged_links=[[row[j] for j in indices] for row,indices in zip(link,(left,right),strict=True)]
            shuffled.update(evaluate(inp[0],patterns,rearranged,rearranged_links,cooling))
    return dict(counts=dict(totals), starts=dict(starts),state_counts=dict(state_counts),
                shuffled={k:v/576 for k,v in shuffled.items()},paths=examples)


def report(base):
    h,d,r=metrics.load_run(base)
    return {kind+('-rest' if cooling else ''):inspect(h,d,r,kind,cooling)
            for kind,cooling in product(('tools','fixed_actions'),(False,True))}


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),ensure_ascii=False,sort_keys=True,indent=2))
