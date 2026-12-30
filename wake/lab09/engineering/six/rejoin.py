"""Replay every hidden reconnection time with both fresh and frozen controls."""

from collections import Counter, defaultdict
from itertools import product

import ledger
from restore import Worker
import world

SETS = {"dev": (11, [2, 4, 5]), "test": (19, [3, 6, 7, 8])}
METHODS = "keep two bare lock global type parity mask_lock mask_type".split()
COLUMNS = ("case cut band "+" ".join(METHODS)+" release return_index visible opportunity1 "
           "opportunity2 "+" ".join(m+"_back" for m in METHODS[1:])+
           " lock_change type_change").split()
EVENTS = ("runs never pre at post hint visible cut_to_visible first_jam no_second "
          "second protected missed extra_between clean_protected "
          "restored no_restore cut_to_back jam_to_back entries "
          "jams early_jams normal_jams changed lost_second gained_second").split()


def deck(stage):
    n, spans = SETS[stage]
    opts = [(0, -1, "0"*n)]
    for period in spans:
        for offset in range(period):
            seq = ["0"]*n
            seq[offset::period] = ["1"]*len(seq[offset::period])
            opts.append((period, offset, "".join(seq)))
    for c, (a, b, order) in enumerate(product(opts, opts, (0, 1))):
        yield world.JobSet(c, order, *a[:2], *b[:2], a[2], b[2])


def execute(c, links, method, times):
    if method == "two":
        return world.play(c, links, "two", job_times=times)
    people = [Worker(method.removeprefix("mask_")) for _ in range(2)]
    unwritten = method.startswith("mask_")
    result = []
    for j, (pair, link) in enumerate(zip(times, links, strict=True)):
        waits = [actor.decide(pair[s]-times[0][s]) for s, actor in enumerate(people)]
        spans = world.service(c.lead, pair, waits, link)
        result.append(world.pack(c.lead, waits, spans))
        for s, actor in enumerate(people):
            assert pair[s]+waits[s]+spans[s] < 10*(j+1)-1
            if unwritten and actor.released and spans[s] > 1:
                actor.receive(actor.base)
                unwritten = False
            else:
                actor.receive(spans[s])
    return "".join(result)


def batch(c, cut, times):
    links = [True]*world.WARM+[j >= cut for j in range(len(c.A))]
    return {m: execute(c, links, m, times) for m in METHODS}


def where(iterable):
    return next(iter(iterable), -1)


def scopes(c, cut, released):
    if cut == len(c.A):
        return ["steady"]
    pre = 0 <= released < cut
    bands = ["rejoined", "ready" if pre else "pending"]
    if pre:
        w, p = c.words()
        if "1" not in p:
            bands.append("peer_normal")
        if w == p:
            bands.append("sync")
    return bands


def fields(c, cut, actual, reference):
    w, p = c.words()
    n = len(w)
    post = {k: world.unpack(v[world.WARM:]) for k, v in actual.items()}
    free = post["bare"]
    release = where(i for i in range(n) if free[i][0] == 0)
    unchanged = world.unpack(reference["bare"][world.WARM:])
    hint = where(i for i in range(n) if free[i][1] != unchanged[i][1])
    visible = hint+1 if 0 <= hint < n-1 else -1
    eligible = range(max(cut, release), n) if release >= 0 else range(n, n)
    danger = [i for i in eligible if w[i] == p[i]]
    first, second = where(danger), where(danger[1:])
    assert [i for i in eligible if free[i][1] > 1] == danger
    if 0 <= release < cut:
        assert first == hint
    bands = scopes(c, cut, release)
    summary = [c.case, cut, bands[min(1, len(bands)-1)], *actual.values(),
               release, hint, visible, first, second]
    changes = {}
    report = {}
    for m in METHODS[1:]:
        seq = post[m]
        assert where(i for i in range(n) if seq[i][0] == 0) == release
        back = [i for i in eligible if i > release and seq[i][0] and not seq[i-1][0]]
        jams = [i for i in eligible if seq[i][1] > 1]
        assert where(jams) == first
        onset = where(back)
        summary.append(onset)
        protected = second >= 0 and seq[second][1] == 1
        between = second >= 0 and any(first < i < second for i in jams)
        gain = loss = changed = False
        if m.startswith("mask_"):
            rival = post[m[5:]]
            changed_at = where(i for i in range(n) if seq[i][0] != rival[i][0])
            changes[m] = changed_at
            changed = changed_at >= 0
            assert not changed or 0 <= first < changed_at
            if second >= 0:
                was = rival[second][1] == 1
                loss, gain = was and not protected, protected and not was
        if m == "type":
            # Test the predicted collision locations, not just their number.
            observed = 0
            early_hits = []
            for i in eligible:
                if w[i] == "1":
                    if int(p[i]) != observed:
                        early_hits.append(i)
                    observed = int(p[i])
            assert early_hits == [i for i in jams if w[i] == "1"]
            expected = where(i for i in eligible if w[i] == p[i] == "0")
            assert [i for i in jams if w[i] == "0"] == ([expected] if expected >= 0 else [])
        data = dict(runs=1, never=release < 0, pre=0 <= release < cut,
                    at=release == cut, post=release > cut,
                    hint=hint >= 0, visible=visible >= 0,
                    cut_to_visible=visible-cut if visible >= 0 else 0,
                    first_jam=first >= 0, no_second=second < 0, second=second >= 0,
                    protected=protected, missed=second >= 0 and not protected,
                    extra_between=between, clean_protected=protected and not between,
                    restored=bool(back), no_restore=first >= 0 and not back,
                    cut_to_back=onset-cut if back else 0, jam_to_back=onset-first if back else 0,
                    entries=len(back), jams=len(jams),
                    early_jams=sum(w[i] == "1" for i in jams),
                    normal_jams=sum(w[i] == "0" for i in jams),
                    changed=changed, lost_second=loss, gained_second=gain)
        report[m] = data
    summary.extend(changes.values())
    return bands, summary, report

def outputs(stage):
    jobs = list(deck(stage))
    totals, events = defaultdict(Counter), defaultdict(Counter)
    data = [[] for _ in range(4)]
    examples = {}
    for c in jobs:
        times = world.dates(c)
        n = len(c.A)
        reference = batch(c, n, times)
        for cut in range(n+1):
            actual = reference if cut == n else batch(c, cut, times)
            bands, row, counts = fields(c, cut, actual, reference)
            data[c.case % len(data)].append(row)
            for band in bands:
                for m, details in counts.items():
                    events[band, m].update(details)
                for scope, start in (("body", world.WARM), ("all", 0)):
                    for m in METHODS:
                        for ref in ("keep", "lock"):
                            ledger.put(totals, (band, scope, m, ref), actual[ref][start:],
                                       actual[m][start:])
            if cut < n:
                stats = ledger.score(actual["lock"], actual["type"])
                labels = dict(wins=stats["cleanBoth"], harm=stats["harmed"],
                              sync_loss="sync" in bands and stats["harmed"],
                              solo_win="peer_normal" in bands and stats["cleanBoth"],
                              masked=counts["mask_type"]["lost_second"],
                              earlier=counts["lock"]["extra_between"],
                              no_chance=counts["bare"]["never"])
                for name, yes in labels.items():
                    if yes and name not in examples:
                        examples[name] = dict(day=c._asdict(), bands=bands,
                                              raw=dict(zip(COLUMNS, row, strict=True)))
    prefix = "rejoin_"+stage+"_"
    out = {prefix+"days.csv": ledger.csv_text(world.JobSet._fields, jobs),
           prefix+"scores.csv": ledger.summary("band scope method against", ledger.SCORES, totals),
           prefix+"events.csv": ledger.summary("band method", EVENTS, events),
           prefix+"examples.json": ledger.readable(examples)}
    for i, rows in enumerate(data):
        out[prefix+str(i)+".csv"] = ledger.csv_text(COLUMNS, rows)
    return out
