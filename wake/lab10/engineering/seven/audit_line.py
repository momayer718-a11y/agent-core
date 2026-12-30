"""Rebuild outcome tables independently of rail, linebook and casebill."""

from collections import Counter, defaultdict

from reconstruct import (check, census, geometry, independent, packed, reader,
                         require, verify_path)


ARMS = ("live", "gear", "fast", "fresh", "stick", "erase", "swap", "opposite", "early", "blank")
CHANGE = ("erase", "swap", "opposite", "early")


def outcome(c, cut, worlds):
    live = worlds["live"]
    act = live.direct
    n = len(act)
    stay = worlds["gear"].times
    forced = worlds["fast"].times
    initial = all(not act[t] and stay[t][0] < forced[t][0] and
                  max(u-v for u, v in zip(stay[t], forced[t])) <= 0 for t in (0, 1))
    shifts = [t for t, value in enumerate(act) if value]
    early, late = [i for i in shifts if i < cut], [i for i in shifts if i >= cut]
    one = min(early, default="")
    two = min(late, default="")
    single = (len(early) == len(late) == 1 and one > 0 and two+1 < n and two-one > 1)
    lost = bool(early and not worlds["erase"].direct[one])
    available = {i for i in range(n) if live.promise[i] == "g"}
    used = set(shifts)
    counts = Counter(live.promise[i] for i in shifts)
    data = dict(key=c.key, size=n, old=int(initial), first=one, second=two,
                moves=len(used), jams=sum(live.jam), openings=sum(not r.stuck for r in live.contact),
                possible=len(available), applied=len(available & used), harmful=counts["h"],
                flat=counts["f"], missed=len(available-used), edge=int(n-1 in used),
                both_single=int(single), erased=int(lost))
    for tag in CHANGE:
        data[tag] = min((i for i in range(n) if act[i] != worlds[tag].direct[i]), default="")
    differences = []
    for s, k in enumerate("abc"):
        a = [t[s] for t in live.times]
        b = [t[s] for t in stay]
        differences.extend(p-q for p, q in zip(a, b))
        data["change_"+k] = sum(a)-sum(b)
        data["worst_"+k] = max(a)-max(b)
        due = (12, 3, 3)[s]
        data["late_"+k] = sum(t > due for t in a)-sum(t > due for t in b)
    data.update(slower=sum(g > 0 for g in differences), faster=sum(g < 0 for g in differences),
                change=sum(differences))
    data["label"] = "harm" if data["slower"] else "gain" if data["faster"] else "flat"
    data["success"] = int(initial and single and lost and used <= available and
                          min(differences) < 0 and max(differences) <= 0)
    return data


def ledger(book, c, positions, worlds):
    """Accumulate bills by the joint histogram of old and new durations."""
    first = next((i for i, a in enumerate(worlds["live"].direct) if a), None)
    for arm in ARMS:
        for ref in (("blank",) if arm == "gear" else ("gear",) if arm in ("live", "blank")
                    else ("gear", "live")):
            hist = book[arm, ref, "all"]
            for i, (a, b) in enumerate(zip(worlds[arm].times, worlds[ref].times)):
                hist[a, b] += 1
                if arm == "live":
                    band = ("never" if first is None else
                            "prior" if i < first else "later" if i > first else "apply")
                    book[arm, ref, band][a, b] += 1
                if arm == "gear" and positions[i][-1]:
                    book[arm, ref, "ridge"][a, b] += 1


def verify_book(stream, book):
    expected = {}
    for (arm, ref, band), entries in book.items():
        for j, side in enumerate("abc"):
            key = (arm, ref, band, side)
            delta = Counter()
            new, old = Counter(), Counter()
            for (x, y), count in entries.items():
                delta[x[j]-y[j]] += count
                new[x[j]] += count
                old[y[j]] += count
            limit = (12, 3, 3)[j]
            total = sum(v*q for v, q in new.items())
            late = sum(q for v, q in new.items() if v > limit)
            expected[key] = dict(arm=arm, ref=ref, part=band, side=side, jobs=new.total(),
                                 total=total, peak=max(new), late=late,
                                 change=total-sum(v*q for v, q in old.items()),
                                 faster=sum(q for v, q in delta.items() if v < 0),
                                 slower=sum(q for v, q in delta.items() if v > 0),
                                 unchanged=delta[0],
                                 saved=-sum(v*q for v, q in delta.items() if v < 0),
                                 lost=sum(v*q for v, q in delta.items() if v > 0),
                                 late_diff=late-sum(q for v, q in old.items() if v > limit))
    for raw in stream:
        key = tuple(raw[k] for k in ("arm", "ref", "part", "side"))
        check(raw, expected.pop(key), "bill")
    require(not expected, "missing costs")


def add_totals(totals, score, models):
    live = models["live"]
    totals.update(cases=1, idle=int(not score["moves"]), no_opportunity=int(not score["possible"]),
                  no_habit=int(not score["old"]), harmed=int(score["label"] == "harm"),
                  improved=int(score["label"] == "gain"), same=int(score["label"] == "flat"),
                  harm_with_lower_total=int(score["label"] == "harm" and score["change"] < 0),
                  congestion=sum(m and not j and v == "h" for m, j, v in
                                 zip(live.direct, live.jam, live.promise)))
    for name in ("size", "old", "moves", "jams", "openings", "possible", "applied", "harmful",
                 "flat", "missed", "edge", "both_single", "erased", "slower", "faster",
                 "change", "success"):
        totals[name] += score[name]
    for tag in CHANGE:
        totals["diff_"+tag] += score[tag] != ""
        totals["added_"+tag] += sum(models[tag].direct) > score["moves"]
        totals["removed_"+tag] += sum(models[tag].direct) < score["moves"]


def witnesses(records):
    """Hold the complete sequence of local contacts fixed and vary only b's release."""
    out = []
    for key, (c, mate, profile, sequence, actions, gains, slots) in records.items():
        twin, _, other, right, alt, opposite, _ = records[mate]
        require(twin == c._replace(key=mate, phase=5), "partner must differ only in phase")
        require(profile == other and sequence == right and actions == alt, "changed local history")
        mask = "".join("1" if a == "g" and b == "h" else "0" for a, b in zip(gains, opposite))
        pre = []
        for i, charge in enumerate(gains):
            if charge == "g":
                pre.append(next((j for j in range(i) if profile[j] == profile[i]
                                 and gains[j] == "h"), None))
        out.append(dict(key=key, twin=mate, good=gains.count("g"), trapped=mask.count("1"),
                        phase_mask="x"+mask, dry=sum(i is not None for i in pre),
                        repeat="x"+"".join("-" if j is None else str(j) for j in pre),
                        power=slots))
    return out


def streams(data, batch, name):
    tag = batch+("_" if name == "bar" else "_"+name+"_")
    common = ("gear", "fast", "fresh", "blank")
    channels = {}
    for arm in ARMS+("scores", "bills"):
        stem = batch+"_" if arm in common else tag
        channels[arm] = reader(data, stem+arm)
    return channels


def audit(data, batch, *, bar_only=False):
    variants = ("bar",) if bar_only else ("bar", "spring", "short")
    streams_in = {name: streams(data, batch, name) for name in variants}
    hist = {v: defaultdict(Counter) for v in variants}
    totals = {v: Counter() for v in variants}
    catalog = reader(data, batch+"_settings")
    evidence = {}
    split = defaultdict(Counter)
    for spec, twin in census(batch):
        check(next(catalog), spec._asdict(), "spec")
        cut, locations = geometry(spec)
        physical = {a: independent(spec, locations, a) for a in ("live", *CHANGE, "blank")}
        base = physical["live"]
        moves = []
        for variant in variants:
            channels = streams_in[variant]
            worlds = {}
            for arm in ARMS:
                record = next(channels[arm])
                worlds[arm] = verify_path(spec, arm, variant, physical.get(arm, base), record, base)
            for arm in CHANGE:
                n = 2 if arm == "early" else 3
                for field in ("times", "direct"):
                    require(getattr(worlds[arm], field)[:n] == getattr(worlds["live"], field)[:n],
                            "premature intervention")
            value = outcome(spec, cut, worlds)
            check(next(channels["scores"]), value, "score")
            add_totals(totals[variant], value, worlds)
            ledger(hist[variant], spec, locations, worlds)
            moves.append(worlds["live"].direct)
            for q, action in zip(base, worlds["live"].direct):
                entry = split[variant, q.u, q.v]
                entry.update(n=1, direct=action, jam=int(q.stuck), mismatch=int(action == q.stuck),
                             good=int(q.change == "g"), harmful=int(q.change == "h"))
        evidence[spec.key] = (spec, twin, locations, tuple(r[:4] for r in base),
                              tuple(moves), "".join(r.change for r in base),
                              sum(q.u*q.u+q.v*q.v <= 2 for q in base))
    require(next(catalog, None) is None, "extra cases")
    for name, streams_for_rule in streams_in.items():
        verify_book(streams_for_rule["bills"], hist[name])
        require(all(next(v, None) is None for v in streams_for_rule.values()), "extra ledger rows")
    summary = [dict(rule=k, **r) for k, r in totals.items()]
    groups = [dict(rule=k[0], u=k[1], v=k[2], **r) for k, r in sorted(split.items())]
    return {batch+"_review.csv": packed(summary), batch+"_loads.csv": packed(groups),
            batch+"_witness.csv": packed(witnesses(evidence))}
