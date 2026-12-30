"""Record the experiment outside the mechanism. 0 means geared and 1 means direct."""

from collections import Counter, defaultdict
import csv
from dataclasses import asdict
from io import StringIO
from typing import NamedTuple

from casebill import cost
from rail import act, cases, engage, touch, work


ARMS = ("live", "gear", "fast", "fresh", "stick", "erase", "swap", "opposite", "early", "blank")
PROBES = ("erase", "swap", "opposite", "early")
LIMITS = (12, 3, 3)
SYMBOLS = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


def csvbytes(rows):
    stream = StringIO()
    out = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return stream.getvalue().encode("ascii")


def digits(items):
    return "x"+"".join(SYMBOLS[k] for k in items)


def sign(current, reference):
    if any(a > b for a, b in zip(current, reference)):
        return "h"
    return "g" if current != reference else "f"


def dates(seq):
    return tuple(tuple(times[j] for times in seq) for j in range(3))


def delta(s, t):
    return "".join("s" if a > b else "f" if a < b else "." for a, b in zip(s, t))


class Trace(NamedTuple):
    contacts: tuple
    direct: tuple
    stalled: tuple
    times: tuple
    promise: str


def scenario(c, jobs, linkage):
    out = {}
    original = tuple(touch(c, jobs))
    for name in ARMS:
        contacts = original if name not in (*PROBES, "blank") else tuple(touch(c, jobs, name))
        moves = act(c, contacts, linkage, name)
        stalled = tuple(int(bool(m) and max(q.u, q.v) > 1) for m, q in zip(moves, contacts))
        times = tuple(q.direct if m else q.geared for m, q in zip(moves, contacts))
        promise = "".join(sign(q.direct, q.geared) for q in contacts)
        out[name] = Trace(contacts, moves, stalled, times, promise)
    return out


def row(c, trace, old):
    data = dict(key=c.key, left=digits(q.a for q in trace.contacts),
                right=digits(q.b for q in trace.contacts), direct=digits(trace.direct),
                stalled=digits(trace.stalled), if_direct=trace.promise)
    for name, seq, ref in zip("abc", dates(trace.times), dates(old.times)):
        data[name] = digits(seq)
        data["delta_"+name] = delta(seq, ref)
    return data


def index(flags):
    return next((i for i, b in enumerate(flags) if b), "")


def assess(c, jobs, all_runs):
    ref = all_runs["gear"]
    live = all_runs["live"]
    moves = live.direct
    old = all(not moves[i] and live.contacts[i].geared[0] < live.contacts[i].direct[0]
              and sign(live.contacts[i].geared, live.contacts[i].direct) == "g" for i in (0, 1))
    cuts = [tuple(i for i, x in enumerate(moves) if x and jobs[i].half == h) for h in (0, 1)]
    first = next(iter(cuts[0]), "")
    second = next(iter(cuts[1]), "")
    returned = all(len(t) == 1 and 0 < t[0] < len(moves)-1
                   and moves[t[0]-1] == moves[t[0]+1] == 0 for t in cuts)
    erased = first != "" and not all_runs["erase"].direct[first]
    price = cost([dict(id=k+str(i), side=k, base=u, trial=v, limit=due)
                  for i, (b, a) in enumerate(zip(ref.times, live.times))
                  for k, u, v, due in zip("abc", b, a, LIMITS)])
    flags = [v for v, m in zip(live.promise, moves) if m]
    harmful = flags.count("h")
    safe = flags.count("g")
    win = old and returned and erased and safe == 2 and price["label"] == "gain"
    outcome = dict(key=c.key, size=len(jobs), old=int(old), first=first, second=second,
                   moves=sum(moves), jams=sum(live.stalled), openings=sum(max(q.u, q.v) <= 1
                   for q in live.contacts), possible=live.promise.count("g"), applied=safe,
                   harmful=harmful, flat=flags.count("f"), missed=live.promise.count("g")-safe,
                   edge=moves[-1], both_single=int(returned), erased=int(erased),
                   label=price["label"], change=price["change"], slower=len(price["slower"]),
                   faster=len(price["faster"]), success=int(win))
    for arm in PROBES:
        outcome[arm] = index(x != y for x, y in zip(moves, all_runs[arm].direct))
    for k, v in price["sides"].items():
        for field, value in v.items():
            outcome[field+"_"+k] = value
    return outcome


def accumulate(book, arm, ref, part, times, old):
    for k, new, prior, limit in zip("abc", times, old, LIMITS):
        v = book[arm, ref, part, k]
        v["jobs"] += 1
        v["total"] += new
        v["peak"] = max(v["peak"], new)
        v["late"] += new > limit
        v["change"] += new-prior
        v["faster"] += new < prior
        v["slower"] += new > prior
        v["unchanged"] += new == prior
        v["saved"] += max(prior-new, 0)
        v["lost"] += max(new-prior, 0)
        v["late_diff"] += (new > limit)-(prior > limit)


def charge(ledger, c, jobs, runs):
    first = index(runs["live"].direct)
    for arm in ARMS:
        ref = "blank" if arm == "gear" else "gear"
        for i, (new, old) in enumerate(zip(runs[arm].times, runs[ref].times)):
            accumulate(ledger, arm, ref, "all", new, old)
            if arm == "live":
                part = ("never" if first == "" else "prior" if i < first else
                        "apply" if i == first else "later")
                accumulate(ledger, arm, ref, part, new, old)
            if jobs[i].ridge and arm == "gear":
                accumulate(ledger, arm, ref, "ridge", new, old)
            if arm in PROBES or arm in ("fast", "stick", "fresh"):
                accumulate(ledger, arm, "live", "all", new, runs["live"].times[i])


def produce(held=False, linkage=engage, prefix="dev"):
    data, ledger = defaultdict(list), defaultdict(Counter)
    for c in cases(held):
        jobs = tuple(work(c))
        runs = scenario(c, jobs, linkage)
        data["settings"].append(asdict(c))
        for arm in ARMS:
            data[arm].append(row(c, runs[arm], runs["gear"]))
        data["scores"].append(assess(c, jobs, runs))
        charge(ledger, c, jobs, runs)
    if len(data["settings"]) != (13824 if held else 2304):
        raise ArithmeticError("incomplete parameter set")
    data["bills"] = [dict(arm=k[0], ref=k[1], part=k[2], side=k[3], **v)
                     for k, v in sorted(ledger.items())]
    return {prefix+"_"+k+".csv": csvbytes(v) for k, v in data.items()}
