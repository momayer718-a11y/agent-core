"""Separate learned experience and mechanical position after the first turn."""

from collections import Counter, defaultdict

import arena
import field
from inspect_run import read
from policy import decide

WAYS = ("stay", "stay_clear", "home", "home_clear", "flip")
EXTRA = ("different new_turn re_split next_diff empty_diff later_diff "
         "suffix_slower suffix_faster").split()
CLASSES = ("n turn_now direct_now tie_now joint_only_turn joint_only_direct "
           "joint_both joint_neither hurt_turn hurt_direct first_case_turn first_case_direct").split()


def branch(events, original, cut, way):
    """Preserve the physical prefix. Start from two independent pasts at the cut."""
    rig = field.RIGS["latch"]
    history = [[], []]
    code = []
    state = 0
    for k, (a, b, priority) in enumerate(events):
        if k == cut+1:
            if way in ("home", "home_clear"):
                state = 0
            if way == "flip":
                state ^= 3
            if way in ("home_clear", "stay_clear"):
                history = [[], []]
        orders = [decide(t, tuple(history[s])) for s, t in enumerate((a, b))]
        if k == cut and way == "force":
            assert sum(orders) == 1
            orders = [0, 0]
        state, _, x, y = field.serve(rig, state, *orders, a, b, priority)
        for j, (elapsed, record) in enumerate(((a, x), (b, y))):
            history[j].append((elapsed, record[-1]))
            code.append(field.CODE[10*orders[j]+record[-1]-elapsed])
    result = "".join(code)
    upto = cut if way == "force" else cut+1
    assert original[:2*upto] == result[:2*upto]
    return result


def spans(trace):
    return tuple(field.CODE.index(ch) % 10 for ch in trace)


def key_at(events, original, cut, who):
    past = []
    for i, pair in enumerate(events[:cut]):
        t = pair[who]
        past.append((t, t+spans(original)[2*i+who]))
    return events[cut][who], tuple(past)


def compare_choice(record, key, j, turn, force, case):
    before = spans(record["local"])[j]
    after = spans(force)[j]
    a = turn[1]
    b = arena.compare(record["direct"], force, 1)[0]
    key.update(n=1, turn_now=before < after, direct_now=before > after, tie_now=after == before,
               joint_only_turn=a and not b[1], joint_only_direct=not a and b[1],
               joint_both=a and b[1], joint_neither=not a and not b[1],
               hurt_turn=turn[4], hurt_direct=b[4])
    if before != after:
        key.setdefault("first_case_turn" if before < after else "first_case_direct", case)


def outcome(base, trace, cut, way, original, stats):
    result = arena.compare(base, trace, 1)[0]
    arena.summarize(stats["all", way], arena.METRICS, result)
    if cut < 0 or cut == 7:
        return -1, -1
    arena.summarize(stats["tail", way], arena.METRICS, result)
    start = 2*cut+2
    t = spans(trace)
    ref = spans(original)
    different = [i for i in range(start, 16) if t[i] != ref[i]]
    first = min(different)//2 if different else -1
    pair = [int(field.CODE.index(ch) >= 10) for ch in trace[start:]]
    separated = way not in ("home", "home_clear")
    recover = -1
    for i in range(0, len(pair), 2):
        separated ^= pair[i] != pair[i+1]
        if separated:
            recover = cut+1+i//2
            break
    extra = dict(different=bool(different), new_turn=bool(sum(pair)), re_split=recover != -1,
                 next_diff=first == cut+1, empty_diff=first != -1 and way == "home_clear",
                 later_diff=first > cut+1,
                 suffix_slower=sum(t[i] > ref[i] for i in different),
                 suffix_faster=sum(t[i] < ref[i] for i in different))
    for group in ("all", "tail"):
        stats[group, way].update(extra)
    return first, recover


def show(stage):
    stats = defaultdict(Counter)
    keys = defaultdict(Counter)
    rows = []
    index = {}
    for job, row in zip(field.inputs(stage), read(stage+"_latch"), strict=True):
        events = field.dates(job)
        case, k = job[0], int(row["turn"])
        original = row["local"]
        versions = [branch(events, original, k, way) if k >= 0 else original for way in WAYS]
        details = [outcome(row["direct"], trace, k, way, original, stats)
                   for trace, way in zip(versions, WAYS, strict=True)]
        force, number = "", -1
        if k >= 0:
            side = int(row["who"])-1
            force = branch(events, original, k, "force")
            key = key_at(events, original, k, side)
            number = index.setdefault(key, len(index))
            turn = arena.compare(row["direct"], original, 1)[0]
            compare_choice(row, keys[key], 2*k+side, turn, force, case)
        rows.append((case, k, *versions, *(v for pair in details for v in pair), force, number))
    totals = [(stage, g, way, *(metrics[x] for x in arena.METRICS+EXTRA))
              for (g, way), metrics in sorted(stats.items())]
    groups = [(stage, index[key], key[0], ".".join(f"{a}-{b}" for a, b in key[1]),
               *(v.get(x, -1 if x.startswith("first_case") else 0) for x in CLASSES))
              for key, v in keys.items()]
    active = [v for v in keys.values() if v["turn_now"] and v["direct_now"]]
    counts = (stage, len(rows), len(groups), sum(v["n"] for v in keys.values()),
              len(active), sum(v["n"] for v in active),
              sum(min(v["turn_now"], v["direct_now"]) for v in active),
              sum(min(v["joint_only_turn"], v["joint_only_direct"]) for v in keys.values()))
    return rows, totals, groups, counts


def outputs():
    tables = {}
    summary, histories, errors = [], [], []
    for stage in ("dev", "test"):
        paths, totals, groups, counts = show(stage)
        columns = " ".join(f"{way}_diff {way}_apart" for way in WAYS)
        tables[stage+"_cut.csv"] = arena.sheet("case turn "+" ".join(WAYS)+" "+columns+
                                                " forced key", paths)
        summary.extend(totals)
        histories.extend(groups)
        errors.append(counts)
    tables["cut_scores.csv"] = arena.sheet("stage scope branch "+" ".join(arena.METRICS+EXTRA),
                                            summary)
    tables["keys.csv"] = arena.sheet("stage key arrival past "+" ".join(CLASSES), histories)
    tables["ambiguity.csv"] = arena.sheet("stage runs keys moves mixed_keys mixed_cases "
                                          "min_wrong_now min_lost_joint", errors)
    return tables
