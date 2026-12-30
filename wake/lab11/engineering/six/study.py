"""Fixed-denominator trials. Only the scorer pairs worlds and substitutes records."""

from collections import Counter
import json

from inherit import decide, hand
from press import MODES, WINDOW, calendars, check, end, first_return, legacy, middle, old

RULES = ("keep", "stop", "erase", "tail", "own", "peer", "either", "both")
TEST = ("own", "peer", "either", "both")


def mark(t):
    return "-" if t is None else str(t)


def grade(base, after, arrival_change=False):
    metrics = []
    for k in (0, 1):
        before = [p[k] for p in base]
        trial = [p[k] for p in after]
        durations = [j.done-j.at for j in trial]
        old_times = [j.done-j.at for j in before]
        for p, q in zip(before, trial, strict=True):
            check((p.at == q.at or arrival_change) and p.done-p.start == q.done-q.start
                  and p.prep == q.prep, "different work")
            check(q.at+q.wait+q.prep == q.send <= q.start < q.done <= q.known, "timeline")
        bound = 3 if k == 0 else 2
        late = sum(v > j.prep+bound for v, j in zip(durations, trial))
        old_late = sum(v > j.prep+bound for v, j in zip(old_times, before))
        metrics.append(dict(
            jobs=len(trial), total=sum(durations), wait=sum(j.wait for j in trial),
            prep=sum(j.prep for j in trial), queue=sum(j.start-j.send for j in trial),
            service=sum(j.done-j.start for j in trial), worst=max(durations), late=late,
            saved=sum(old_times)-sum(durations), late_change=late-old_late,
            worst_change=max(durations)-max(old_times),
            slower=sum(a < b for a, b in zip(old_times, durations)),
            faster=sum(a > b for a, b in zip(old_times, durations))))
    return metrics


def outcome(metrics):
    hurt = any(v["saved"] < 0 or v["late_change"] > 0 or v["worst_change"] > 0 for v in metrics)
    win = metrics[0]["saved"] > 0 and not hurt and all(v["slower"] == 0 for v in metrics)
    return "save" if win else ("hurt" if hurt else "other")


def warmup():
    a, b = old(False), old(True)
    result = {"all": grade(a, b)}
    for label, take in (("short", lambda p: p[0].prep == 0),
                        ("long", lambda p: p[0].prep != 0)):
        result[label] = grade(tuple(filter(take, a[2:])), tuple(filter(take, b[2:])))
    return result


def empty_metric():
    return dict(sides=[Counter(), Counter()], peak=[Counter(), Counter()])


def add_metric(book, metrics):
    for i, v in enumerate(metrics):
        book["sides"][i].update(v)
        book["peak"][i][str(v["worst"])] += 1


def arm_record():
    return dict(all=empty_metric(), last=empty_metric(), choices=Counter(),
                fork=Counter(), effect=Counter())


def store_arm(arm, answer, full, tail, cut, effect, truth):
    cancel = answer is True
    arm["fork"][mark(cut if cancel else None)] += 1
    arm["effect"][mark(effect if cancel else None)] += 1
    arm["choices"].update(dict(
        runs=1, dropped=int(cancel), pending=int(answer is None), kept=int(answer is False),
        safe=int(cancel and truth == "save"), mistaken=int(cancel and truth == "hurt"),
        missed=int(not cancel and truth == "save"), other=int(truth == "other")))
    add_metric(arm["all"], full[cancel])
    add_metric(arm["last"], tail[cancel])


def site(pattern, flip, lag, mode, start, book, separate=False):
    wait = start[2][0].wait
    extension = dict(long_prep=6, long_wait=0) if separate else {}
    section = middle(pattern, flip, lag, mode, wait, **extension)
    reference = middle((0,)*len(pattern), flip, lag, mode, wait, **extension)
    prefix = start+section
    cut = WINDOW*len(prefix)
    info = legacy(prefix, cut)
    packet = hand(info, separate=separate)
    check(len(packet[2]) <= 4, "retention budget")
    answers = decide(info, separate)
    check(answers["erase"] is None, "answer without history")
    kept = end(len(prefix), wait, mode)
    dropped = end(len(prefix), 0, mode)
    original = prefix+kept
    trial = prefix+dropped
    initial = start+reference+kept
    normal = grade(initial, original, True)
    full = [grade(original, original), grade(original, trial)]
    tail = [grade(kept, kept), grade(kept, dropped)]
    effect = min((min(x.done, y.done) for p, q in zip(kept, dropped)
                  for x, y in zip(p, q) if x.done != y.done), default=None)
    truth = outcome(full[1])
    check(truth == outcome(tail[1]), "prefix changes classification")
    add_metric(book["arrival"], normal)
    own = answers["own"] is not None
    peer = answers["peer"] is not None
    book["schedule"].update(dict(
        runs=1, early=sum(pattern), none=int(not any(pattern)),
        late_only=int(any(pattern) and not own and not peer),
        own_only=int(own and not peer), peer_only=int(peer and not own), both=int(own and peer),
        available=int(own or peer), added_cost=-sum(v["saved"] for v in normal),
        cost_runs=int(any(v["slower"] for v in normal))))
    for method in RULES:
        store_arm(book["arms"][method], answers[method], full, tail, cut, effect, truth)
    return dict(h=info, answer=answers, prefix=prefix, cut=cut, loss=truth, effect=effect,
                delta=[v["saved"] for v in full[1]], packet=packet)


def new_site():
    return dict(schedule=Counter(), arrival=empty_metric(), arms={k: arm_record() for k in RULES})


def new_pair():
    return dict(events=Counter(), visit=Counter(), view=Counter(), actions=Counter(),
                edits={}, changes={})


def effects(book, scene, other, label, prep, separate):
    history, partner = scene["h"], other["h"]
    sel = next((i for i, (x, y) in enumerate(zip(history, partner, strict=True))
                if i >= 9 and x[0] < history[0][0] and x[2] == prep
                and x[3] is not None and y[3] is not None), None)
    for kind in ("mask", "swap"):
        key = label+"/"+str(prep)+"/"+kind
        edited = list(history)
        if sel is not None:
            replacement = None if kind == "mask" else partner[sel][3]
            edited[sel] = history[sel][:3]+(replacement,)
        check(sum(a != b for a, b in zip(edited, history)) <= 1, "second change")
        revised = decide(edited, separate)
        record = book["edits"].setdefault(key, Counter())
        record.update(dict(runs=1, eligible=int(sel is not None), changed=int(tuple(edited) != history)))
        for method in TEST:
            before, after = scene["answer"][method], revised[method]
            sign = int(after is True)-int(before is True)
            target = book["changes"].setdefault(key+"/"+method, Counter())
            target.update(dict(
                changed=int(before != after), action=int(bool(sign)), result=int(bool(sign) and
                scene["effect"] is not None), fewer=int(sign < 0), more=int(sign > 0),
                saved_a=sign*scene["delta"][0], saved_b=sign*scene["delta"][1]))


def paired(book, left, right, separate=False):
    at, when = first_return(left["prefix"], right["prefix"], left["cut"])
    book["events"][mark(at)] += 1
    book["visit"][mark(when)] += 1
    equal = left["h"] == right["h"]
    check(equal == (when is None), "receipt and view")
    check(left["cut"] == right["cut"], "handoff clocks")
    book["view"].update(dict(pairs=1, same=int(equal), packet_same=int(left["packet"] == right["packet"]),
                             same_opposite=int(equal and left["loss"] != right["loss"]),
                             too_late=int(at is not None and when is None)))
    for method in TEST:
        x, y = left["answer"][method], right["answer"][method]
        split = (x is True) != (y is True)
        check(not (equal and split), "different action from equal input")
        book["actions"][method+"/fork"] += int(split)
        book["actions"][method+"/visible_no_fork"] += int(not equal and not split)
    for prep in (0, 6 if separate else 4):
        effects(book, left, right, "first", prep, separate)
        effects(book, right, left, "second", prep, separate)


def run(n, separate=False):
    start = old(long_prep=6, long_wait=0) if separate else old()
    sites = {m: new_site() for m in MODES}
    comparisons = {"stay_move": new_pair(), "short_move": new_pair(), "stay_short": new_pair()}
    for pattern, flip, lag in calendars(n):
        scenes = {m: site(pattern, flip, lag, m, start, sites[m], separate) for m in MODES}
        for key, book in comparisons.items():
            left, right = key.split("_")
            paired(book, scenes[left], scenes[right], separate)
    expected = 8*4**n
    for report in sites.values():
        check(report["schedule"]["runs"] == expected, "denominator")
        for book in report["arms"].values():
            check(sum(book["fork"].values()) == sum(book["effect"].values()) == expected, "clocks")
            for side in book["all"]["sides"]:
                check(side["jobs"] == (13+4*n)*expected, "work")
                check(side["total"] == sum(side[k] for k in ("wait", "prep", "queue", "service")),
                      "missing time")
    return dict(groups=n, sites=sites, comparisons=comparisons)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n"


def emit(n):
    print(encode(dict(earlier=warmup(), study=run(n))), end="")
