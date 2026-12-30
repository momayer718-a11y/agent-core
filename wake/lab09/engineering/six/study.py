"""First study, paired exposures and substitutions, without disclosing either to actors."""

from collections import Counter, defaultdict

import world
from ledger import (SCORES, bucket, csv_text, departures, first_difference,
                    moves, put, readable, recoveries, score, summary)

FORKS = ("runs no_early early_last changed_return masked_return visible changed_action "
         "stopped no_stop exits on_shared late_only resumed entries jam_after "
         "jam_immediate early_success_at_end hidden_changed swapped_changed "
         "hide_cost_change swap_cost_change opposite_now").split()
INFO = ("early first_return first_visible first_choice stop resume stop_count resume_count "
        "jam hidden swapped opposite").split()


def first(seq):
    return seq[0] if seq else -1


def metrics(c, wire, both, policy, digit):
    arm = both[wire]
    name = "split" if wire == "shared" else "shared"
    w, p = c.words()
    prefix = world.WARM
    word = arm[policy]
    other = both[name][policy]
    work = world.unpack(word)
    paired = world.unpack(other)
    k = w.find("1")
    early = k+prefix if k >= 0 else -1
    ret = first_difference([x[1] for x in work], [x[1] for x in paired])
    visible = ret+1 if 0 <= ret < len(work)-1 else -1
    fork = first_difference(moves(word), moves(other))
    assert fork < 0 or 0 <= visible <= fork
    stop = departures(word)
    resume = recoveries(word)
    jam = [i for i, (t, d, _) in enumerate(work) if i >= prefix and t == 0 and d > 1]
    hidden, swapped = arm["hide"+digit], arm["swap"+digit]
    h = first_difference(moves(word), moves(hidden))
    s = first_difference(moves(word), moves(swapped))
    start = first(stop)
    # At the first actual stop, were the local histories equal, with the
    # current wait cheaper on the shared machine and dearer on separate ones?
    opposite = start >= 0 and work[:start] == paired[:start] and w[start-prefix] == p[start-prefix]
    if opposite:
        assert moves(other)[start] == 0
        assert world.unpack(both["shared"][policy])[start] == (0, 4, 3)
        assert world.unpack(both["split"][policy])[start] == (0, 1, 1)
        assert world.unpack(both["shared"]["keep"])[start] == (1, 1, 1)
        assert world.unpack(both["split"]["keep"])[start] == (1, 1, 1)
    counters = Counter(runs=1, no_early=k < 0, early_last=early == len(word)-1,
                       changed_return=ret >= 0, masked_return=k >= 0 and ret < 0,
                       visible=visible >= 0, changed_action=fork >= 0,
                       stopped=bool(stop), no_stop=not stop, exits=len(stop),
                       on_shared=bool(stop) and wire == "shared",
                       late_only=ret == len(word)-1, resumed=bool(resume),
                       entries=len(resume), jam_after=bool(jam),
                       jam_immediate=bool(jam) and start == jam[0],
                       early_success_at_end=w[-1] == "1" and work[-1][:2] == (1, 1),
                       hidden_changed=h >= 0, swapped_changed=s >= 0,
                       hide_cost_change=not score(word, hidden)["flat"],
                       swap_cost_change=not score(word, swapped)["flat"], opposite_now=opposite)
    values = (early, ret, visible, fork, start, first(resume), len(stop), len(resume),
              first(jam), h, s, int(opposite))
    return counters, values


def outputs(stage):
    totals, forks = defaultdict(Counter), defaultdict(Counter)
    days = list(world.inputs(stage))
    raw = {w: [] for w in ("shared", "split")}
    example = {}
    for c in days:
        both = world.series(c)
        kind = bucket(c)
        for wire, arm in both.items():
            for mode in world.ARMS:
                for scope, part in (("all", slice(None)), ("body", slice(world.WARM, None))):
                    put(totals, (wire, scope, mode, "keep"), arm["keep"][part], arm[mode][part])
                    if mode == "keep":
                        put(totals, (wire, scope, mode, "plain"), arm["plain"][part], arm[mode][part])
                    if mode.startswith(("hide", "swap")):
                        ref = "one" if mode[-1] == "1" else "two"
                        put(totals, (wire, scope, mode, ref), arm[ref][part], arm[mode][part])
            put(totals, (wire, "warm", "keep", "direct"), arm["direct"][:world.WARM],
                arm["keep"][:world.WARM])
            extras = []
            for digit, rule in (("1", "one"), ("2", "two")):
                values, data = metrics(c, wire, both, rule, digit)
                for label in ("all", kind):
                    forks[wire, rule, label].update(values)
                extras.extend(data)
                if wire == "shared":
                    for field in ("no_early", "swapped_changed", "opposite_now", "jam_after",
                                  "late_only", "hidden_changed"):
                        if values[field] and rule+"_"+field not in example:
                            example[rule+"_"+field] = dict(case=c._asdict(), group=kind,
                                                           traces=both, first=dict(zip(INFO, data)))
            raw[wire].append([c.case, kind, *(arm[k] for k in world.ARMS), *extras])
    stem = stage+"_"
    records = {stem+"days.csv": csv_text(world.JobSet._fields, days),
               stem+"scores.csv": summary("wire scope method against", SCORES, totals),
               stem+"forks.csv": summary("wire method group", FORKS, forks),
               stem+"examples.json": readable(example)}
    for wire, rows in raw.items():
        columns = ["case", "group", *world.ARMS, *(x+q for q in "12" for x in INFO)]
        records[stem+wire+".csv"] = csv_text(columns, rows)
    return records
