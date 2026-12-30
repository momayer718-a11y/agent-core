"""Generate complete, lossless paired traces. All comparisons are external."""

from collections import Counter, defaultdict
from csv import writer
from functools import lru_cache
from io import StringIO
import json

import field

METRICS = (
    "runs joint joint_no_slower any_slower harmed one_better transfer net_up net_only "
    "unchanged neutral only_faster slower faster turns waits outside queue service "
    "totalA totalB worstA worstB lateA lateB betterA betterB hurtA hurtB "
    "baseA baseB net").split()
TIMING = (
    "runs no_turn first_A first_B first_both last_pair split no_change moved_then_same "
    "gain_now gain_later never_faster joint_later joint_not_clean joint_only_local "
    "joint_only_hold joint_vs_stale stale_vs_joint shift_wins earlier_shift "
    "patches patch_changed patch_outcome patch_lost patch_gained").split()


def sheet(header, rows):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    names = header.split()
    out.writerow(names)
    for row in rows:
        assert len(row) == len(names)
        out.writerow(row)
    return buf.getvalue()


def pretty(obj):
    return json.dumps(obj, sort_keys=True, indent=2)+"\n"


@lru_cache(maxsize=8192)
def side(word):
    raw = [field.CODE.index(x) for x in word]
    dur = tuple(n % 10 for n in raw)
    return (dur, sum(dur), max(dur), sum(t > 4 for t in dur),
            sum(10 <= x < 20 for x in raw), sum(x >= 20 for x in raw))


def change(old, new):
    before, after = side(old), side(new)
    differences = [x-y for x, y in zip(after[0], before[0], strict=True)]
    better = after[1] < before[1] and after[2] <= before[2] and after[3] <= before[3]
    hurt = any(after[j] > before[j] for j in (1, 2, 3))
    slow = [i for i, v in enumerate(differences) if v > 0]
    fast = [i for i, v in enumerate(differences) if v < 0]
    return better, hurt, slow, fast, before[1], after


@lru_cache(maxsize=65536)
def compare(base, trace, fee):
    a, b = (change(base[j::2], trace[j::2]) for j in (0, 1))
    ax, ah, sa, fa, v, x = a
    bx, bh, sb, fb, w, y = b
    joint = ax and bx
    slower = len(sa)+len(sb)
    faster = len(fa)+len(fb)
    turns = x[4]+y[4]
    waits = x[5]+y[5]
    outside = turns*fee+waits
    service = 2*len(base)
    net = v+w-x[1]-y[1]
    total = (1, joint, joint and not slower, bool(slower), ah or bh, ax != bx,
             net == 0 and x[1] != v, net > 0, net > 0 and not joint, not slower and not faster,
             not (ax or bx or ah or bh), bool(faster) and not slower, slower, faster, turns,
             waits, outside, x[1]+y[1]-outside-service, service, x[1], y[1], x[2], y[2],
             x[3], y[3], ax, bx, ah, bh, v, w, net)
    assert len(total) == len(METRICS)
    first = tuple(min(s, default=-1) for s in (sa+fa, sb+fb, fa, fb, sa, sb))
    return total, first


def summarize(counter, columns, record):
    for name, value in zip(columns, record, strict=True):
        counter[name] += value


def split_at(rig, plan):
    state = 0
    for i, (a, b) in enumerate(zip(plan[::2], plan[1::2], strict=True)):
        state = (state if rig.holds else 0) ^ a ^ b
        if state and rig.ports == 2:
            return i
    return -1


def encounter(rig, events, traces, scores, timing):
    base = traces["direct"]
    main = traces["local"]
    commands = field.actions(main)
    counts, first = compare(base, main, rig.fee)
    joint, clean = counts[1], counts[2]
    wins = {}
    for method, row in traces.items():
        if not row:
            continue
        stats = compare(base, row, rig.fee)[0]
        wins[method] = stats[1]
        summarize(scores[method], METRICS, stats)
    selected = field.first(events, commands)
    index = min((k for k, _ in selected.values()), default=-1)
    moment = min((events[k][s] for k, s in selected.values()), default=-1)
    mask = sum(2**i for i in selected)
    gain = min((v for v in first[2:4] if v >= 0), default=-1)
    split = split_at(rig, commands)
    all_shifts = sum(wins[k] for k in field.ROTATIONS)
    earlier = sum(1 for method in field.ROTATIONS
                  if wins[method] and any(field.actions(traces[method])[:2*max(0, index)]))
    timing.update(runs=1, no_turn=not selected, first_A=mask == 1, first_B=mask == 2,
                  first_both=mask == 3, last_pair=index == 7, split=split >= 0,
                  no_change=counts[9], moved_then_same=bool(selected) and counts[9],
                  gain_now=gain >= 0 and gain == index, gain_later=gain > index,
                  never_faster=gain == -1, joint_later=joint and gain > index,
                  joint_not_clean=joint and not clean, joint_only_local=joint and not wins["same"],
                  joint_only_hold=not joint and wins["same"],
                  joint_vs_stale=joint and not wins["stale"],
                  stale_vs_joint=not joint and wins["stale"], shift_wins=all_shifts,
                  earlier_shift=earlier)
    for s, (k, _) in selected.items():
        method = ("patchA", "patchB")[s]
        edited = traces[method]
        assert edited[:2*k] == main[:2*k]
        j = 2*k+s
        assert field.actions(edited)[j] == 0
        changed = any(field.CODE.index(x) % 10 != field.CODE.index(y) % 10
                      for x, y in zip(main, edited, strict=True))
        timing.update(patches=1, patch_changed=1, patch_outcome=changed,
                      patch_lost=joint and not wins[method], patch_gained=not joint and wins[method])
    return (index, moment, mask, split, *first, int(joint), int(clean), all_shifts)


def sample(stage, machine, jobs, tally, clocks):
    raw = []
    rig = field.RIGS[machine]
    for job in jobs:
        events = field.dates(job)
        traces = field.series(rig, events)
        info = encounter(rig, events, traces, tally, clocks)
        raw.append((job[0], *(traces[k] for k in field.METHODS), *info))
    return sheet("case "+" ".join(field.METHODS)+" turn moment who split changeA changeB "
                 "fasterA fasterB slowerA slowerB joint clean shifts", raw)


def outputs(stage):
    jobs = field.inputs(stage)
    records = {stage+"_arrivals.csv": sheet("case A B priority gap", jobs)}
    totals, timings = [], []
    for machine in field.RIGS:
        stats = defaultdict(Counter)
        clocks = Counter()
        records[stage+"_"+machine+".csv"] = sample(stage, machine, jobs, stats, clocks)
        totals.extend((machine, method, *(stats[method][k] for k in METRICS))
                      for method in field.METHODS)
        timings.append((machine, *(clocks[k] for k in TIMING)))
    records[stage+"_scores.csv"] = sheet("machine method "+" ".join(METRICS), totals)
    records[stage+"_forks.csv"] = sheet("machine "+" ".join(TIMING), timings)
    if stage == "dev":
        records["opposite.json"] = pretty(field.three())
    return records
