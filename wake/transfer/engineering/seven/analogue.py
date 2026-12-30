"""Supplement to the second step. Compare matched triples of ordinary work."""

from collections import Counter, defaultdict
from pathlib import Path

from persistence import Pair, Result, interpret
from scope import usefully_old, votes_source
from survey import Bills, csv_bytes, save, table
from yard import BEFORE, COST, ROUTES, TAIL, advice, designs, phase, schedule, tag


def past_match(calendar, work, j):
    """Latest all-ordinary triple completed before the short job started."""
    cue = calendar.cue[j:j+3]
    for p in range(j-3, -1, -1):
        if any(calendar.short[p:p+3]) or calendar.cue[p:p+3] != cue:
            continue
        if all((work[p+k] ^ work[j+k]) < 64 for k in range(3)):
            return p
    return None


def veto(history, warnings, cue, vote):
    if not vote & 1:
        return False
    for mask in range(4):
        if vote & (8 << mask):
            for event, alert in zip(history, warnings):
                if alert and ((event >> 1) & mask) == (cue & mask):
                    return True
    return False


def choose(calendar, route, shadow):
    history, flags = (), ()
    data = bytearray()
    references = bytearray()
    decisions = bytearray()
    default = False
    tail = 0
    for n, day in enumerate(calendar.dates):
        j = n-3
        if j >= 0 and calendar.short[j] and data[j] & 64:
            p = past_match(calendar, data, j)
            change = p is not None and bool((data[p+2] ^ data[j+2]) & 16)
            references.append(0 if p is None else p+1+128*change)
            history = (*history[-5:], 2*calendar.cue[j]+int(not data[j] & 32))
            flags = (*flags[-5:], change)
        vote = advice(history, calendar.cue[n])
        grant = default and not calendar.short[n] and bool(vote & 1)
        blocked = grant and veto(history, flags, calendar.cue[n], vote)
        decisions.append(2 if blocked else int(grant))
        w = default and (shadow or not grant or blocked)
        code = phase(route, day)[tail+4*int(w)]
        data.append(code)
        default |= bool(code & 32)
        tail = TAIL[code]
    return bytes(data), bytes(decisions), bytes(references)


def z_study(source, length):
    src = votes_source(source)
    cut = 6+length*10
    outputs = defaultdict(list)
    cost = Bills()
    policy = defaultdict(Counter)
    guard = defaultdict(Counter)
    worst = defaultdict(Counter)
    examples = []
    current = None
    for key in designs(length):
        calendar = schedule(key)
        if key[:3] != current:
            current = key[:3]
            engines = {}
        for route in ROUTES:
            name = tag(key)
            original = next(src)
            if name != original["case"] or route != original["route"]:
                raise ValueError("z input order")
            k, x, direct = (bytes.fromhex(original[label]) for label in "KXI")
            old = usefully_old(calendar, route, k, direct)
            scopes = ("all", "old") if old else ("all",)
            z, own, records = choose(calendar, route, False)
            common, shadow, controls = choose(calendar, route, True)
            if common != k or (route == "C0" and z != x):
                raise ValueError("controls")
            if not all((u != 0) == (v != 0) == (a < 64)
                       for u, v, a in zip(own[cut:], shadow[cut:], x[cut:])):
                raise ValueError("veto disabled should reconstruct X")
            end = len(k)
            cost.add(calendar, route, "learn_Z-K", k, z, 6, cut)
            cost.add(calendar, route, "test_Z-K", k, z, cut, end)
            cost.add(calendar, route, "test_Z-X", x, z, cut, end)
            where = key.h, route
            if where not in engines:
                engines[where] = Pair(route, calendar.dates)
            engine = engines[where]
            isolated = [i for i in range(cut+1, end-1) if z[i-1] >= 64 > z[i] and z[i+1] >= 64]
            first = isolated[0] if isolated else None
            if first is not None:
                out = engine.follow(first, z[first])
                record = interpret(out)
                examples.append([name, route, first, *out])
                for scope in scopes:
                    worst[route, scope].update(n=1, **record)
            correct = 0
            for i in range(cut, end):
                if own[i] == 1:
                    codes = phase(route, calendar.dates[i])
                    before = BEFORE[z[i]]
                    old_a = COST[route][codes[4+before]]
                    new_a = COST[route][codes[before]]
                    correct += old_a[0] > new_a[0] and old_a[1] >= new_a[1]
                if not shadow[i]:
                    continue
                out = engine.follow(i, k[i])
                good = out.nowA < 0 and out.nowB <= 0
                harm = out.loopC > 0 or out.loopD > 0
                cancel = shadow[i] == 2
                tally = dict(allow_x=1, good_x=good, risk=good and harm, safe=good and not harm,
                             reject_risk=good and harm and cancel,
                             reject_safe=good and not harm and cancel,
                             keep_safe=good and not harm and not cancel,
                             reject_wrong=not good and cancel,
                             remaining_risk=good and harm and not cancel,
                             hidden=good and harm and out.worse < 4,
                             remaining_hidden=good and harm and out.worse < 4 and not cancel)
                for scope in scopes:
                    guard[route, scope].update(tally)
            used = own[cut:].count(1)
            stats = dict(n=1, archived=len(records), matched=sum(bool(t) for t in records),
                         warnings=sum(t > 127 for t in records),
                         common_matched=sum(bool(t) for t in controls),
                         common_warnings=sum(t > 127 for t in controls),
                         changed=own[cut:].count(2) > 0, veto=own[cut:].count(2),
                         release=used, proper=correct, wrong=used-correct,
                         single=len(isolated), selected=first is not None,
                         shadow_flip=sum(u != v for u, v in zip(own[cut:], shadow[cut:])))
            for scope in scopes:
                policy[route, scope].update(stats)
            outputs[key.b].append([name, route, z.hex(), records.hex(), controls.hex(),
                                   "".join(map(str, own[cut:])), "".join(map(str, shadow[cut:])),
                                   len(isolated), first if first is not None else ""])
    header = ["case", "route", "Z", "refs", "shadow_refs", "actions", "shadow", "strict", "first"]
    result = {"z_"+b+".csv": csv_bytes([header, *entries]) for b, entries in outputs.items()}
    result["z_decisions.csv"] = table(policy, ["route", "scope"])
    result["z_bills.csv"] = cost.export()
    result["z_screen.csv"] = table(guard, ["route", "scope"])
    result["z_isolated.csv"] = table(worst, ["route", "scope"])
    result["z_pulses.csv"] = csv_bytes([["case", "route", "n", *Result._fields], *examples])
    return result


if __name__ == "__main__":
    inputs = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_x_*.csv")}
    save(z_study(inputs, 3), "dev")
