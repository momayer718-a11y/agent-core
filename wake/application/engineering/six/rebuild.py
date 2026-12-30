"""Pure reconstruction, with no imports from workers, selectors or empirical scoring."""

import hashlib
import json
from collections import Counter
from unittest import TestCase

T = TestCase()


def same(a, b):
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        T.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))


def development():
    return [[w, d, g, "B", 12, 2, pattern] for w in ["stay", "move", "buffer"]
            for d in ["shared", "separate", "batch"] for g in range(2)
            for pattern in ["000000000000", "000000100000", "000000001000", "000000000001"]]


def basic(past, where):
    return int(where is None or past[where][1] is not True)


FIRST = {"single": basic}


def model(case, label, selectors):
    world, delivery, fixed, priority, p, cost, schedule = case
    work = [[], []]
    flags = []
    log = []
    outlet, collision = "", ""
    axis = [4+p*k for k in range(13)]
    due = [base-int(c) for base, c in zip(axis, schedule)]+[axis[-1]]
    pos = schedule.find("1")
    stop = pos if pos >= 0 else 8
    for k in range(12):
        a = due[k]
        b = axis[k]-(3 if k > 5 and world != "stay" else 1)
        observed = None if k == 0 else work[0][-1][4] == a
        flags.append(observed)
        if k:
            outlet += "b" if delivery == "batch" else "x" if delivery == "shared" and b == axis[k]-1 else "r"
        history = []
        for j, (arrival, wait, sent, end, known) in enumerate(work[0]):
            history.append([arrival-due[j-1] if j else None, flags[j], end-sent if known <= a else None])
        positions = [n for n in range(2, k) if history[n][0] < history[1][0]]
        where = min(positions, default=None)
        if where is not None:
            if label.endswith("_swap"):
                history[where][1] = not history[where][1]
            if label.endswith("_mask"):
                history[where][1] = None
        move = 0
        if k and history[0][2] is not None and history[0][2] > 2:
            if label == "keep":
                move = 1
            elif label == "stop":
                move = int(k <= stop)
            elif label == "gap":
                move = int(where is None)
            elif label != "direct":
                fn = selectors[label.split("_")[0]]
                move = fn(history, where)
        log.append([history, move])
        open_time = max(a, axis[k] if fixed else a, work[0][-1][4] if k else a)
        offer = open_time+move
        peer = b+1+2*int(world == "buffer" and k >= 6)
        loser = "." if offer != peer else "1" if k > 5 and priority == "A" else "0"
        collision += loser
        x = offer+1+cost*int(loser == "0")
        y = peer+1+cost*int(loser == "1")
        # The courier cannot deliver earlier than the next window. A sleeping
        # recipient learns the completion only on waking up.
        unblock = axis[k+1]-1
        if delivery == "batch" or (delivery == "shared" and (k < 5 or world == "stay")):
            unblock += 1
        work[0].append([a, move, offer, x, max(due[k+1], unblock)])
        work[1].append([b, 0, peer, y, y])
    code = hashlib.sha256(json.dumps(log, separators=(",", ":")).encode()).hexdigest()
    return [*work, flags, outlet, collision, code]


def block(record, case, selectors):
    same(record["case"], case)
    names = ["direct", "keep", "stop", "gap"]
    for version in selectors:
        names.extend([version+s for s in ("", "_mask", "_swap")])
    same(sorted(record), ["arms", "calm", "case"])
    same(sorted(names), sorted(record["arms"]))
    same(record["calm"], model(case[:6]+["0"*12], "keep", selectors))
    for name in names:
        expected = model(case, name, selectors)
        same(expected, record["arms"][name])
        writes = set()
        for rows in expected[:2]:
            T.assertEqual(len(rows), 12)
            for arrived, wait, send, done, learned in rows:
                T.assertLessEqual(arrived+wait, send)
                T.assertLess(send, done)
                T.assertLessEqual(done, learned)
                T.assertNotIn(done-1, writes)
                writes.add(done-1)


def count_values(first, second, n=12):
    loss, change, slowed, faster, match = [], [], [], [], []
    for side in (0, 1):
        old, new = [[r[3]-r[0] for r in trace[side][:n]] for trace in (first, second)]
        change.append(sum(old)-sum(new))
        slowed.append(sum(b > a for a, b in zip(old, new)))
        faster.append(sum(b < a for a, b in zip(old, new)))
        assess = (sum(old)-sum(new), max(old)-max(new),
                  sum(x >= 3 for x in old)-sum(x >= 3 for x in new))
        loss.append(min(assess) < 0)
        match.append(not any(assess))
    extra = first[4][:n].count(".")-second[4][:n].count(".")
    ok = change[0] > 0 and not any(loss)
    return {k: int(v) for k, v in dict(count=1, gain=ok, clean=ok and not sum(slowed),
            both=ok and change[1] > 0, harm=any(loss), hurt_a=loss[0], hurt_b=loss[1],
            transfer=change[0] > 0 and change[1] < 0, a_saved=change[0], b_saved=change[1],
            net=sum(change), a_slower=slowed[0], b_slower=slowed[1], a_faster=faster[0],
            b_faster=faster[1], slower=sum(slowed)>0, more_ties=extra>0, fewer_ties=extra<0,
            extra_ties=extra, unchanged=all(match)).items()}


def audit(trace, pos, p):
    if pos is None or pos+1 == len(trace[0]):
        return None
    current = trace[0][pos+1][0]
    previous = trace[0][:pos+1]
    newest = max(k[-1] for k in previous)
    T.assertEqual(newest, previous[-1][4])
    return [current, max(current, newest), max(current, newest+p), None]


def derived(row, selectors):
    spec, executions = row["case"], row["arms"]
    hold = executions["keep"]
    candidates = [k for k, val in enumerate(spec[-1]) if int(val)]
    pos = candidates[0] if candidates else None
    finish = 12 if pos is None else pos+1
    values = {k: count_values(hold, v) for k, v in executions.items() if k != "keep"}
    values["calendar"] = count_values(row["calm"], hold)
    values["before"] = count_values(row["calm"], hold, finish)
    values["old"] = count_values(executions["direct"], hold, 6)
    forced = values["stop"]
    status = "helps" if forced["gain"] else "harms" if forced["harm"] else (
        "identical" if executions["stop"][:2] == hold[:2] else "other")
    timing = {}
    for name in selectors:
        trial = executions[name]
        signals = []
        for attr in ("keep", name+"_mask", name+"_swap"):
            other = executions[attr]
            for s, j in ((0, 1), (0, 3), (1, 3)):
                changes = [i for i in range(12) if trial[s][i][j] != other[s][i][j]]
                signals.append(min(changes, default=None))
        timing[name] = signals
        for suffix in ("mask", "swap", "gap"):
            values[name+"_vs_"+suffix] = count_values(
                executions["gap" if suffix == "gap" else name+"_"+suffix], trial)
        dropped = len([r for r in trial[0][1:] if r[1] == 0]) > 0
        risk = values["before"]
        values[name+"_choices"] = dict(count=1, drop=int(dropped),
             missed=int(not dropped and forced["gain"]), false_stop=int(dropped and forced["harm"]),
             clean_start=int(values[name]["gain"] and not risk["slower"] and risk["extra_ties"] <= 0),
             absent=int(not candidates), last=int(pos == 11), flipped=int(signals[6] is not None),
             available=int(bool(candidates) and pos < 11))
        values[name+"_choices"][status+("_drop" if dropped else "_stay")] = 1
    return values, dict(at=pos, force=status, decisions=timing, cert=audit(hold, pos, spec[4]))


def verify(cases, records, result, selectors=FIRST):
    T.assertEqual(len(cases), len(records))
    output = {}
    timing = []
    for spec, record in zip(cases, records):
        block(record, spec, selectors)
        values, when = derived(record, selectors)
        timing.append(when)
        for key in [spec[0], spec[1], "gate%d" % spec[2], spec[3], "all"]:
            section = output.setdefault(key, {})
            for tag, numbers in values.items():
                section.setdefault(tag, Counter()).update(numbers)
    same(result["timing"], timing)
    same(result["counts"], output)
    same(sorted(result), ["counts", "timing"])
