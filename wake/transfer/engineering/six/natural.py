"""Let both policies continue from ordinary work, masking just one update."""

from collections import Counter, defaultdict
from functools import cache
from math import lcm
from pathlib import Path

from crossings import STOP, TIME, WAIT, arrivals, jobs
from cycles import memory, solo
from initial import save
from measure import encode, flags_line
from second import ledger
from viewgroups import groups


def signal(past, at):
    return [[at-a, w, s-a, d-a, k-a] for (a, w, s, d, k) in past]


def next_choice(case, observed, keep):
    # Earlier downstream work cannot block either upstream flow.
    h = case.h
    drop = bytes.fromhex(observed["D"])
    old, new = TIME[keep[h+1]], TIME[drop[h+1]]
    if old[0] == new[0] or (old[0]-new[0])*(old[1]-new[1]) < 0:
        raise ValueError("missing or opposing upstream target")
    orders = [arrivals(case, n) for n in range(STOP)]
    local = [row[0] for row in jobs(orders, keep)]
    return (int(old[0] < new[0]), signal(local[:h], local[h][0]),
            signal(local[:h+1], local[h+1][0]), old[:2], new[:2])


def prediction(inputs):
    result = [["scope", "when", "n", "hold", "drop", "groups", "repeated",
               "conflicts", "minimum", "first", "second"]]
    details = [["b", "h", "prefer_wait", "keep_A", "keep_B", "drop_A", "drop_B"]]
    for (b, h), (w, _, _, u, v) in inputs.items():
        details.append([b, h, w, *u, *v])
    for scope in ("all", "constant", "changing"):
        for idx, when in ((1, "before"), (2, "after")):
            rows = [dict(id=b+"_"+str(h), action=info[0], signal=info[idx])
                    for (b, h), info in inputs.items()
                    if scope == "all" or (len(set(b)) == 1) == (scope == "constant")]
            verdict = groups(rows)
            n = sum(r["action"] for r in rows)
            result.append([scope, when, len(rows), n, len(rows)-n, verdict["groups"],
                           verdict["repeated"], verdict["conflicts"], verdict["minimum"],
                           *(verdict["first"] or ("", ""))])
    return {"prediction.csv": encode(result), "targets.csv": encode(details)}


def entry(case, record, omit):
    last = record[-1]
    w = last >> 7
    if last & 64:
        w = 1
    elif not omit and case.h == STOP-1:
        w = 0
    return 8*w + memory(last)


def day_map(early, b, c, d, e):
    # For these isolated early jobs the median of three preceding gaps is 16.
    entries = []
    for state in range(16):
        w = state >> 3
        tied = int(w-early == 3*b)
        next_w = int(tied or (w and not early))
        r = w-early + 2*tied
        tail, times = solo((r, c, d, e), state & 7)
        entries.append((8*next_w+tail, (w+2+2*tied, 1+tied, *times)))
    return entries


day_map = cache(day_map)


def joint_map(day):
    table = day_map(*day)
    moves = []
    for left in range(16):
        a, x = table[left]
        for right in range(16):
            b, y = table[right]
            diff = tuple(v-u for u, v in zip(x, y))
            pay = sum(bit for bit, value in zip((16, 8, 4, 2, 1), diff) if value)
            moves.append((16*a+b, left ^ right, pay, diff))
    return moves


joint_map = cache(joint_map)


def natural_cycle(case, keep, local, prefix_cost):
    size = len(case.b)
    phase = lcm(size, 20)
    days = [joint_map((n % 20 == case.h, *(int(w[n % size]) for w in case[:4])))
            for n in range(STOP, STOP+phase)]
    state = 16*entry(case, keep, True) + entry(case, local, False)
    path, seen = [], {}
    for i in range(phase*256+1):
        cursor = i % phase, state
        if cursor in seen:
            start = seen[cursor]
            break
        if i == phase*256:
            raise ValueError("unresolved natural continuation")
        seen[cursor] = i
        move = days[i % phase][state]
        path.append(move)
        state = move[0]

    last = max((n for n, (x, y) in enumerate(zip(keep, local))
                if WAIT[x][0] != WAIT[y][0]), default=-1)
    actions = costs = 0
    delta = [0]*5
    before = list(prefix_cost)
    for n, (_, change, pay, diff) in enumerate(path):
        if n < start:
            if change & 8:
                last = n+STOP
            dest = before
        else:
            actions |= change
            costs |= pay
            dest = delta
        if pay:
            for j in range(5):
                dest[j] += diff[j]
    after = -1 if actions & 8 else last+1
    return start, len(path)-start, after, actions, costs, *before, *delta


def outcome(values):
    _, _, after, action, cost, *numbers = values
    early, loop = numbers[:5], numbers[5:]
    synced = after >= 0
    return dict(n=1, upstream_persist=not synced, acted_ever=after != 0,
                downstream=bool(action & 7), payment=bool(cost & 7),
                choice_only=bool(action & 7 and not cost & 7),
                c=bool(action & 4), d=bool(action & 2), e=bool(action & 1),
                C_up=loop[2] > 0, D_up=loop[3] > 0, E_up=loop[4] > 0,
                C_down=loop[2] < 0, D_down=loop[3] < 0, E_down=loop[4] < 0,
                any_up=max(loop[2:]) > 0, any_down=min(loop[2:]) < 0,
                pre_up=sum(early) > 0, pre_down=sum(early) < 0,
                net_up=sum(loop) > 0, net_down=sum(loop) < 0,
                cost_but_tie=bool(cost and sum(loop) == 0),
                pre_win_loop_loss=sum(early) < 0 and sum(loop) > 0,
                pre_loss_loop_win=sum(early) > 0 and sum(loop) < 0)


def supplement(source):
    rows = defaultdict(list)
    counts = defaultdict(Counter)
    exposures = {}
    fields = ["b", "c", "d", "e", "h", "transient", "period", "after_A", "actions", "times",
              *("pre_"+p for p in "ABCDE"), *("cycle_"+p for p in "ABCDE")]
    for case, observed, keep, local in ledger(source):
        if observed["status"] == "live":
            token = (case.b, case.h)
            if token not in exposures:
                exposures[token] = next_choice(case, observed, keep)
        prefix = [int(observed[p+"_total"]) for p in "ABCDE"]
        values = natural_cycle(case, keep, local, prefix)
        rows[case.b].append([*case, *values])
        data = outcome(values)
        for scope in ("all", observed["status"], "act", "miss", "valid"):
            if scope in ("act", "miss", "valid") and observed[scope] != "1":
                continue
            counts[scope].update(data)
    out = prediction(exposures)
    out["natural.csv"] = flags_line(counts)
    for b, records in rows.items():
        out["free_"+b+".csv"] = encode([fields, *records])
    return out


if __name__ == "__main__":
    files = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_cases_*.csv")}
    save(supplement(files), "dev")
