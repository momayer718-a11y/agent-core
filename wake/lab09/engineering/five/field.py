"""Two independent arrival streams, persistent hardware and paired controls."""

from functools import lru_cache
from itertools import combinations, product
from typing import NamedTuple

from policy import decide


class Rig(NamedTuple):
    penalty: int
    fee: int
    holds: bool = True
    ports: int = 2


RIGS = {
    "latch": Rig(2, 1),
    "instant": Rig(2, 0),
    "hot": Rig(3, 1),
    "free": Rig(0, 1),
    "reset": Rig(2, 1, False),
    "serial": Rig(0, 1, True, 1),
}
CODE = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ROTATIONS = tuple("shift"+str(i) for i in range(1, 7))
METHODS = ("direct", "local", "erased", "wait", "fixed", "stale", "same",
           *ROTATIONS, "patchA", "patchB")


def inputs(stage):
    if stage == "dev":
        words = [f"{x:04b}"*2 for x in range(16)]
        gap, first = 3, "01010101"
    elif stage == "test":
        words = sorted("".join("1" if t in chosen else "0" for t in range(8))
                       for chosen in combinations(range(8), 3))
        gap, first = 2, "00110110"
    else:
        raise ValueError("stage")
    second = "".join(str(1-int(x)) for x in first)
    return [(j, a, b, priority, gap)
            for j, (a, b, priority) in enumerate(product(words, words, (first, second)))]


def dates(job):
    _, a, b, order, gap = job
    return tuple((12*i+gap*int(a[i]), 12*i+gap*int(b[i]), int(order[i]))
                 for i in range(len(a)))


def spend(rig, action):
    return (0, rig.fee, 1)[action]


@lru_cache(maxsize=8192)
def serve(rig, phase, a, b, at_a, at_b, leader):
    """Process submissions in receipt order on each port; all prior work is clear."""
    locations = (phase & 1, phase >> 1) if rig.holds else (0, 0)
    starts = [0, 0]
    positions = []
    queues = [[] for _ in range(rig.ports)]
    requests = []
    for side, act, r in ((0, a, at_a), (1, b, at_b)):
        position = locations[side] ^ int(act == 1)
        positions.append(position)
        delivered = r+spend(rig, act)
        requests.append(delivered)
        queues[position % rig.ports].append((delivered, int(side != leader), side))
    collision = False
    for queue in queues:
        pending = sorted(queue)
        free = -1
        if len(pending) == 2 and pending[0][0] == pending[1][0]:
            collision = True
            free = pending[0][0]+rig.penalty
        for delivered, _, side in pending:
            starts[side] = max(delivered, free)
            free = starts[side]+2
    return (sum(v << i for i, v in enumerate(positions)), collision,
            (requests[0], starts[0], starts[0]+2), (requests[1], starts[1], starts[1]+2))


def play(rig, events, method, plan=None, patch=None):
    memories = [[], []]
    phase = 0
    coded = []
    for t, (left, right, lead) in enumerate(events):
        commands = []
        # No completion from the current pair is delivered as a local input.
        # Each side has only one job here. The other side cannot observe it.
        for side, r in enumerate((left, right)):
            if plan is not None:
                act = plan[2*t+side]
            elif method == "fixed":
                act = int(t != 0)
            elif method == "wait":
                act = 2*int(t != 0)
            elif method == "direct":
                act = 0
            else:
                past = memories[side]
                if patch == (t, side):
                    # Only the last remembered completion is changed.
                    last = past[-1][0]
                    past[-1] = (last, last+2)
                if method == "erased":
                    past = []
                elif method == "stale":
                    past = past[:-1]
                act = decide(r, tuple(past))
            assert t or act == 0
            commands.append(act)
        # Both decisions are immutable before assigning capacity or scoring.
        phase, _, x, y = serve(rig, phase, *commands, left, right, lead)
        for side, r, result in ((0, left, x), (1, right, y)):
            end = result[-1]
            assert 2 <= end-r < 10 and end < 12*(t+1)
            memories[side].append((r, end))
            coded.append(CODE[10*commands[side]+end-r])
    return "".join(coded)


def actions(trace):
    return [CODE.index(v)//10 for v in trace]


def first(events, plan):
    changed = [(events[i//2][i % 2], i//2, i % 2) for i, v in enumerate(plan) if v == 1]
    if not changed:
        return {}
    moment = min(changed)[0]
    return {side: (i, side) for r, i, side in changed if r == moment}


def series(rig, events):
    result = {method: play(rig, events, method) for method in METHODS[:6]}
    plan = actions(result["local"])
    pauses = [v*2*rig.fee for v in plan]
    result["same"] = play(rig, events, "scheduled", pauses)
    for shift, method in enumerate(ROTATIONS, 1):
        shifted = [0, 0]+plan[-2*shift:]+plan[2:-2*shift]
        result[method] = play(rig, events, "scheduled", shifted)
    patch = first(events, plan)
    for side, name in enumerate(("patchA", "patchB")):
        result[name] = play(rig, events, "local", patch=patch[side]) if side in patch else ""
    return result


def three():
    """Hand-specified two futures, one common local history. Not a sample."""
    traces = []
    for final_b in (24, 27):
        events = [(0, 3, 0), (12, 12, 1), (24, final_b, 0)]
        normal = play(RIGS["latch"], events, "local")
        for decision in (0, 1):
            commands = actions(normal)
            commands[4] = decision
            trace = play(RIGS["latch"], events, "scheduled", commands)
            traces.append({"arrival_B": final_b, "decision_A": decision,
                           "trace": trace, "times": timeline("latch", events, trace)})
    return traces


def timeline(machine, events, trace):
    """Restore every event and channel from its action and elapsed time."""
    rig = RIGS[machine]
    phase = 0
    table = []
    for t, (left, right, lead) in enumerate(events):
        commands = actions(trace[2*t:2*t+2])
        phase, jam, x, y = serve(rig, phase, *commands, left, right, lead)
        for side, arrival, record in ((0, left, x), (1, right, y)):
            submitted, start, end = record
            assert CODE.index(trace[2*t+side]) % 10 == end-arrival
            table.append(dict(id="AB"[side]+str(t), arrived=arrival, action=commands[side],
                              port=((phase >> side) & 1) % rig.ports, collision=jam,
                              times=list(record), outside=submitted-arrival, queue=start-submitted,
                              service=end-start, total=end-arrival, late=end-arrival > 4))
    return table
