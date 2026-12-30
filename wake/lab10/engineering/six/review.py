"""Audit frozen records without the simulator, policies or original scoring code."""

from collections import Counter
from calendar_check import (Audit, clock, compare, duration, grid, read, requests,
                            require, unpack, write)
from outcome_check import assessed, Ceiling, Costs


CONTROL = ("now", "keep", "quit", "plain")
LIVE = ("usual", "hide", "message", "cool", "body", "other")


def streams(batch, data, variant):
    base = batch if variant == "base" else batch + "_" + variant
    names = LIVE + CONTROL if variant == "base" else LIVE if variant == "guard" else ()
    if names:
        series = {name: read(data, base+"_"+name) for name in names}
    else:
        series = {"usual": read(data, base)}
    return series, read(data, base+"_pairs")


def reconstruct(spec, variant, streams_in, audit, shared):
    from calendar_check import verify_row
    actual = [{k: ref[k] for k in CONTROL} for ref in shared] if shared else [{}, {}]
    pending = []
    for arm, records in streams_in.items():
        for side in (0, 1):
            record = next(records)
            compare(record, dict(pair=spec.key, away=side))
            dates = requests(spec, side, arm == "plain")
            actions = [unpack(record["wait_" + tag], spec.event+8) for tag in ("a", "b")]
            donor = actual[1-side]["usual"] if arm in ("body", "message") else None
            rebuilt = clock(spec, dates, actions, arm, donor)
            actual[side][arm] = rebuilt
            audit.choices(spec, rebuilt, variant, arm, donor)
            pending.append((side, record, rebuilt))
    for side, record, rebuilt in pending:
        verify_row(record, rebuilt, actual[side]["keep"])
    for group in actual:
        raw = group["usual"]
        for arm in group:
            if arm in ("usual", "plain", "now"):
                continue
            n = spec.event + (1 if arm in ("body", "cool", "other") else 2)
            for drive in ("a", "b"):
                require(getattr(group[arm], drive)[:n] == getattr(raw, drive)[:n], "history moved")
    return actual


def aggregate(count, pair, row, worlds):
    e = pair.event
    exact = pair.lead - pair.load == 1
    count.update(n=1, habit=row["habit"], passive=row["passive"],
                 need=row["need"], free=row["free"], no_lead=int(pair.lead == 0),
                 exact=int(exact), read_diff=int(worlds[0]["keep"].a[e+1] != worlds[1]["keep"].a[e+1]),
                 visible=int(row["visible"] != ""), split=int(row["choice"] != ""),
                 wrong=row["wrong"], back=int(row["stay_back"] != ""), retired=row["retired"],
                 missed=1-row["retired"], success=row["success"],
                 hidden_wrong=int(row["wrong"] and
                                  (row["visible"] == "" or row["visible"] > row["stay_stop"])))
    if "stay_read" in row:
        for branch in ("stay", "away"):
            if row["success"]:
                for mode in ("hide", "message", "cool", "body", "other"):
                    count[branch + "_" + mode] += row[branch + "_" + mode] != ""
        if row["success"]:
            for j, group in enumerate(worlds):
                for side in ("a", "b"):
                    old = getattr(group["keep"], side)
                    plain = getattr(group["plain"], side)
                    count["pulse_cost_"+str(j)+"_"+side] += sum(map(duration, old))-sum(map(duration, plain))


def audit(data, batch, *, base_only=False):
    variants = ("base",) if base_only else ("base", "guard", "constant", "proxy")
    tests = {name: streams(batch, data, name) for name in variants}
    cost = {name: Costs() for name in variants if name in ("base", "guard")}
    results = {key: Counter() for key in variants}
    decisions, limit = Audit(), Ceiling()
    chosen = {}
    coverage = read(data, batch+"_settings")
    for spec in grid(batch):
        compare(next(coverage), spec._asdict(), "grid")
        shared = None
        for name in variants:
            channels, rows = tests[name]
            both = reconstruct(spec, name, channels, decisions, shared)
            if name == "base":
                shared = both
                if not base_only:
                    limit.add(spec, shared)
            output = assessed(spec, both, name in cost)
            compare(next(rows), output, "assessment")
            aggregate(results[name], spec, output, both)
            if name == "guard":
                chosen[spec.key] = output["success"]
            if name in cost:
                cost[name].collect(both, spec.event)
    require(next(coverage, None) is None, "extra parameters")
    for channels, counts in tests.values():
        for stream in [counts, *channels.values()]:
            require(next(stream, None) is None, "extra records")
    for name, ledger in cost.items():
        ledger.verify(data, batch if name == "base" else batch+"_guard")
    fields = sorted(set().union(*[set(r) for r in results.values()]))
    summary = [dict(rule=mode, **{k: value.get(k, "") for k in fields}) for mode, value in results.items()]
    output = {batch+"_review.csv": write(summary),
              batch+"_decisions.csv": write(decisions.results())}
    if not base_only:
        output[batch+"_ceiling.csv"] = limit.verify(data, batch, chosen)
    return output
