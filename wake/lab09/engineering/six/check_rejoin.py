"""Second implementation of the reconnection study from scheduled advances.

This checker imports only the independent calendar. It derives each first
release from consecutive early returns and counts changes of decision by class.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path

import audit

METHODS = ("keep", "two", "bare", "lock", "global", "type", "parity", "mask_lock", "mask_type")


def load(stage):
    stem = "rejoin_"+stage+"_"
    params = ([2, 4, 5], 11) if stage == "dev" else ([3, 6, 7, 8], 19)
    menu = audit.menu(*params)
    days = audit.read(stem+"days")
    n = params[1]
    assert len(days) == 2*len(menu)**2
    channels = {}
    for index in range(4):
        for row in audit.read(stem+str(index)):
            c, cut = int(row["case"]), int(row["cut"])
            assert c % 4 == index and (c, cut) not in channels
            channels[c, cut] = row
    assert len(channels) == len(days)*(n+1)
    public = json.loads(Path(stem+"examples.json").read_bytes())
    for example in public.values():
        c = example["day"]["case"]
        k = example["raw"]["cut"]
        assert {a: str(v) for a, v in example["raw"].items()} == channels[c, k]
        assert {a: str(v) for a, v in example["day"].items()} == days[c]
    for c, day in enumerate(days):
        a, b = divmod(c//2, len(menu))
        assert int(day["case"]) == c and int(day["lead"]) == c % 2
        assert (int(day["pa"]), int(day["fa"]), day["A"]) == menu[a]
        assert (int(day["pb"]), int(day["fb"]), day["B"]) == menu[b]
        mirror = (b*len(menu)+a)*2+1-c % 2
        for j in range(n+1):
            row, mate = channels[c, j], channels[mirror, j]
            assert all(row[f] == mate[f] for f in row if f != "case")
            yield day, j, row, channels[c, n]


def release_after(w, p, cut):
    advances = [i for i in range(len(w)) if w[i] == "1"]
    good = {i for i in advances if i < cut or p[i] == "1"}
    return next((b+1 for a, b in zip(advances, advances[1:])
                 if a in good and b in good and b+1 < len(w)), -1)


def reconstruct(w, p, cut, start, method, word):
    n = len(w)
    if method in ("keep", "two"):
        audit.replay(w, p, [True]*5+[i >= cut for i in range(n)], word, method)
    assert word[:5] == "0EGGG" and len(word) == n+5
    jobs = audit.decode(word[5:])
    alarms = []
    for i, (waited, d, e) in enumerate(jobs):
        if i < start or start < 0 or method == "keep":
            prescribed = 1
        elif method == "two":
            prescribed = waited  # Already checked in the streaming replay.
        elif method == "bare":
            prescribed = 0
        else:
            evidence = alarms[1:] if method.startswith("mask_") else alarms
            if method.endswith("lock"):
                prescribed = int(bool(evidence))
            elif method.endswith("type"):
                prescribed = sum(w[t] == w[i] for t in evidence) % 2
            elif method == "global":
                prescribed = len(evidence) % 2
            elif method == "parity":
                prescribed = sum((i-t) % 2 == 0 for t in evidence) % 2
            else:
                raise ValueError(method)
        assert waited == prescribed
        assert (d, e) == audit.calendar(-int(w[i]), -int(p[i]), prescribed, i >= cut)
        if 0 <= start <= i and d > 1:
            alarms.append(i)
    if method != "keep":
        assert audit.initial(i for i, val in enumerate(jobs) if val[0] == 0) == start
    return jobs, alarms


def exposure(w, p, cut, first):
    valid = [i for i in range(cut, len(w)) if 0 <= first <= i]
    coincident = [i for i in valid if w[i] == p[i]]
    normal = [i for i in valid if w[i] == p[i] == "0"]
    milestones = [i for i in valid if w[i] == "1"]
    series = "0"+"".join(p[t] for t in milestones)
    switches = [t for t, a, b in zip(milestones, series[:-1], series[1:], strict=True) if a != b]
    return coincident, sorted(normal[:1]+switches)


def measurements(row, w, p, cut, first, inactive, methods, hits):
    danger, predicted = exposure(w, p, cut, first)
    assert predicted == hits["type"]
    assert hits["bare"] == danger
    hit, again = audit.initial(danger), audit.initial(danger[1:])
    initial = methods["bare"]
    gap = audit.initial(i for i, (x, y) in enumerate(zip(initial, inactive, strict=True))
                        if x != y)
    seen = gap+1 if 0 <= gap < len(w)-1 else -1
    if 0 <= first < cut:
        assert gap == hit
    expected = dict(release=first, return_index=gap, visible=seen,
                    opportunity1=hit, opportunity2=again)
    result = {}
    for mode in METHODS[1:]:
        history = methods[mode]
        starts = [i for i in range(1, len(w)) if history[i-1][0] < history[i][0]]
        back = audit.initial(starts)
        expected[mode+"_back"] = back
        alarms = hits[mode]
        assert audit.initial(alarms) == hit
        second = len(danger) >= 2
        protected = second and again not in alarms
        between = second and len(alarms) > 1 and alarms[1] < again
        changed = lost = saved = False
        if mode.startswith("mask_"):
            base = mode[5:]
            altered = audit.initial(i for i in range(len(w)) if methods[base][i] != history[i])
            assert altered < 0 or hit < altered
            expected[base+"_change"] = altered
            changed = altered >= 0
            lost = second and again not in hits[base] and not protected
            saved = second and again in hits[base] and protected
        result[mode] = Counter(runs=1, never=first < 0, pre=0 <= first < cut, at=first == cut,
                               post=first > cut, hint=gap >= 0, visible=seen >= 0,
                               cut_to_visible=max(seen-cut, 0), first_jam=hit >= 0,
                               no_second=not second, second=second, protected=protected,
                               missed=second and again in alarms, extra_between=between,
                               clean_protected=protected and not between,
                               restored=back != -1, no_restore=hit >= 0 and back < 0,
                               cut_to_back=max(0, back-cut), jam_to_back=max(0, back-hit),
                               entries=len(starts), jams=len(alarms),
                               early_jams=sum(int(w[i]) for i in alarms),
                               normal_jams=sum(1-int(w[i]) for i in alarms),
                               changed=changed, lost_second=lost, gained_second=saved)
    for name, val in expected.items():
        assert int(row[name]) == val, (row, name, val)
    return result

def run(stage):
    events, scores = defaultdict(Counter), defaultdict(Counter)
    rows = traces = jobs = 0
    for day, cut, row, steady in load(stage):
        w, p = audit.ordered(day)
        n = len(w)
        first = release_after(w, p, cut)
        methods, alarms = {}, {}
        for k in METHODS:
            methods[k], alarms[k] = reconstruct(w, p, cut, first, k, row[k])
            traces += 1
            jobs += 2*(n+5)
        reference = audit.decode(steady["bare"])[5:]
        report = measurements(row, w, p, cut, first, reference, methods, alarms)
        if cut == n:
            groups = ["steady"]
        elif 0 <= first < cut:
            groups = ["ready", "rejoined"]
            if w == p:
                groups.append("sync")
            if p == "0"*n:
                groups.append("peer_normal")
        else:
            groups = ["pending", "rejoined"]
        assert row["band"] == groups[0]
        for group in groups:
            for m in METHODS:
                if m != "keep":
                    events[group, m].update(report[m])
                for key in ("lock", "keep"):
                    scores[group, "all", m, key].update(audit.price(row[key], row[m]))
                    scores[group, "body", m, key].update(audit.price(row[key][5:], row[m][5:]))
        rows += 1
    root = "rejoin_"+stage+"_"
    audit.verify_table(root+"events", "band method", events)
    audit.verify_table(root+"scores", "band scope method against", scores)
    assert rows == (3456 if stage == "dev" else 25000)
    return {root+"audit.csv": audit.sheet("rows traces jobs mirrored", [(rows, traces, jobs, rows)])}
