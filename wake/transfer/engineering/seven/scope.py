"""On-history predictions, one-job interventions, regrouping and matched screens."""

from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path

from persistence import Pair, Result, interpret
from survey import Bills, csv_bytes, identify, save, score, table
from yard import BEFORE, COST, ROUTES, designs, learned, phase, schedule, strategies, tag


def guarded(receipts, j):
    return not receipts[j] & 32 and (
        (receipts[j+1] & 16)+(receipts[j+2] & 16) <=
        (receipts[j-2] & 16)+(receipts[j-1] & 16))


def usefully_old(clock, route, k, always):
    for member in (0, 1):
        u, v = [[COST[route][t][member]+(0 if member else clock.prep[i])
                 for i, t in enumerate(trace[:6])] for trace in (always, k)]
        if sum(v) >= sum(u) or max(v) > max(u):
            return False
    return True


def recombine(key, clock, cut):
    alt = schedule(key._replace(s=(key.s+1) % len(key.b)))
    return clock._replace(prep=clock.prep[:cut]+alt.prep[cut:],
                          cue=clock.cue[:cut]+alt.cue[cut:])


def variant(clock, route, trace, vote, cut):
    seen = set(clock.cue[:cut])
    result = Counter(n=1, truly_new=0, first_short=0, first_regular=0, first_used=0,
                     first_wrong=0, first_missed=0, no_entry=0, unbacked=0, unbacked_wrong=0)
    for n in range(cut, len(trace)):
        new = clock.cue[n] not in seen
        seen.add(clock.cue[n])
        result["truly_new"] += new
        if clock.short[n]:
            result["first_short"] += new
            continue
        codes = phase(route, clock.dates[n])
        old = COST[route][codes[4+BEFORE[trace[n]]]]
        drop = COST[route][codes[BEFORE[trace[n]]]]
        good = drop[0] < old[0] and drop[1] <= old[1]
        used = trace[n] < 64
        missing = bool(vote[n] & 128)
        result["first_regular"] += new
        result["first_used"] += new and used
        result["first_wrong"] += new and used and not good
        result["first_missed"] += new and not used and good
        result["no_entry"] += missing
        result["unbacked"] += missing and used
        result["unbacked_wrong"] += missing and used and not good
    return result


def screen(totals, first, second, result, status):
    usable = status["now_good"]
    risk = status["risky"]
    ask = first and usable
    switched = second and not first
    totals.update(seen=1, allow_x=first, allow_y=second,
                  x_wrong=first and not usable, y_wrong=second and not usable,
                  good_x=ask, risk=ask and risk, safe=ask and not risk,
                  reject_risk=ask and risk and not second,
                  reject_safe=ask and not risk and not second,
                  keep_safe=ask and not risk and second,
                  extra=switched, extra_wrong=switched and not usable,
                  extra_risk=switched and risk, good_y=second and usable,
                  risk_y=second and usable and risk,
                  front_clean=ask and status["forever_upstream"],
                  hidden=ask and status["upstream_then_harm"],
                  hidden_y=second and status["upstream_then_harm"],
                  delayed=ask and status["hidden_on_day"],
                  pre_increase=ask and status["prefix_up"],
                  with_action_gap=ask and status["persists"],
                  with_cost_gap=ask and bool(result.times & 3),
                  lost_upstream=ask and bool(result.worse & 12))


class Histories:
    """No future or party names in the decision key. Labels are post hoc only."""

    def __init__(self):
        self.buckets = defaultdict(dict)
        self.first = {}
        self.examples = {}

    def add(self, route, family, key, label, name):
        kind = (route, family)
        entry = self.buckets[kind].setdefault(key, [0, 0, name, label])
        entry[int(label)] += 1
        if label != entry[3]:
            self.first.setdefault(kind, (entry[2], name))

    def export(self):
        data = [["route", "sample", "opportunities", "risk", "groups", "mixed",
                 "minimum", "first", "opposite"]]
        for k, classes in sorted(self.buckets.items()):
            pairs = list(classes.values())
            data.append([*k, sum(e[0]+e[1] for e in pairs), sum(e[1] for e in pairs),
                         len(pairs), sum(min(e[:2]) > 0 for e in pairs),
                         sum(min(e[:2]) for e in pairs), *self.first.get(k, ("", ""))])
        return csv_bytes(data)


def votes_source(data):
    for name in sorted(data):
        if name.startswith("x_") and name[2] in "01":
            yield from csv.DictReader(StringIO(data[name].decode("ascii")))


def inspect(data, length):
    header_y = ["case", "route", "Y", "P", "votes", "first", "strict", "proper",
                "wrong", "missed", "reuse", "old", "XK", "YK", "Xv", "Xv_votes",
                "Yv", "Yv_votes"]
    header_p = ["b", "c", "d", "h", "route", "n", *Result._fields]
    header_a = ["case", "route", "model", "n", *Result._fields]
    yrows, matched, actual = (defaultdict(list) for _ in range(3))
    survey, filter_stats, novel, pulses, counts = (defaultdict(Counter) for _ in range(5))
    witnesses = {}
    groups = Histories()
    bills = Bills()
    cut = 6+10*length
    rows = votes_source(data)
    old_signature = None
    for key in designs(length):
        clock = schedule(key)
        swap = recombine(key, clock, cut)
        if key[:3] != old_signature:
            old_signature = key[:3]
            engines = {}
        b = key.b
        name = tag(key)
        for route in ROUTES:
            previous = next(rows)
            if previous["case"] != name or previous["route"] != route:
                raise ValueError("mismatched records")
            runs = {m: bytes.fromhex(previous[m]) for m in "IKNX"}
            k = runs["K"]
            old = usefully_old(clock, route, k, runs["I"])
            runs["Y"], proposal, first = learned(clock, route, guarded)
            runs["P"] = strategies(clock, route, "P", first)
            if route == "C0" and runs["Y"] != runs["X"]:
                raise ValueError("unobserved return changed decisions")
            metrics, isolated = identify(clock, route, runs["Y"], proposal)
            metrics.update(score(bills, clock, route, runs, "Y"))
            bills.add(clock, route, "test_Y-X", runs["X"], runs["Y"], cut, len(k))
            survey[route, "all"].update(metrics)
            if old:
                survey[route, "old"].update(metrics)
                xmetrics, _ = identify(clock, route, runs["X"], bytes.fromhex(previous["votes"]))
                for z in ("upstream", "tail_job", "hidden_job", "net_up"):
                    xmetrics[z] = 0
                xk = bills.add(clock, route, "oldqualified_X-K", k, runs["X"], cut, len(k))
                xmetrics["upstream"] = xk[0][1] < xk[0][0] and not (xk[0][-1] or xk[1][-1])
                xmetrics["tail_job"] = bool(xk[2][-1] or xk[3][-1])
                xmetrics["hidden_job"] = xmetrics["upstream"] and xmetrics["tail_job"]
                xmetrics["net_up"] = sum(v-u for u, v, *_ in xk) > 0
                survey[route, "old_X"].update(xmetrics)
            bills.add(clock, route, "learn_Y-X", runs["X"], runs["Y"], 6, cut)

            suffix = []
            old_x, xk, _ = learned(clock, route, shadow=True)
            old_y, yk, _ = learned(clock, route, guarded, shadow=True)
            if k != old_x or k != old_y:
                raise ValueError("a shadow vote affected work")
            for mode in "XY":
                trace, vote, _ = (learned(swap, route) if mode == "X"
                                  else learned(swap, route, guarded))
                if trace[:cut] != runs[mode][:cut]:
                    raise ValueError("recombination anticipated")
                suffix.extend((trace[cut:].hex(), vote[cut:].hex()))
                novel[route, mode].update(variant(swap, route, trace, vote, cut))
            yrows[b].append([name, route, runs["Y"].hex(), runs["P"].hex(), proposal.hex(),
                             isolated[0] if isolated else "", len(isolated),
                             *(metrics[z] for z in ("proper", "wrong", "missed", "history_reuse")),
                             int(old), xk[cut:].hex(), yk[cut:].hex(), *suffix])

            where = (route, key.h)
            if where not in engines:
                engines[where] = Pair(route, clock.dates)
            engine = engines[where]
            scopes = ("all", "old") if old else ("all",)
            for version, time in (("X", previous["first"]), ("Y", isolated[0] if isolated else "")):
                for scope in scopes:
                    counts[route, scope, version].update(inputs=1, selected=time != "")
                if time == "":
                    continue
                n = int(time)
                out = engine.follow(n, runs[version][n])
                actual[b].append([name, route, version, n, *out])
                stats = interpret(out)
                for scope in scopes:
                    pulses[route, scope, version].update(n=1, **stats)
                if stats["upstream_then_harm"]:
                    witnesses.setdefault((route, version, "isolated"), (name, n, out))

            # Under the default, each decision history is represented by one
            # byte per old job and a final byte with only the current cues.
            cues = bytes(((0 if g is None else g-14) << 2) | context
                         for g, context in zip(clock.gaps, clock.cue))
            observed = bytes(cue | (code & 112) for cue, code in zip(cues, k))
            for i in range(cut, len(k)):
                if clock.short[i]:
                    continue
                out = engine.follow(i, k[i])
                if not key.s:
                    matched[b].append([b, key.c, key.d, key.h, route, i, *out])
                first = bool(xk[i] & 1)
                second = bool(yk[i] & 1)
                stats = interpret(out)
                for scope in scopes:
                    screen(filter_stats[route, scope], first, second, out, stats)
                if not first or not stats["now_good"]:
                    continue
                history = observed[:i]+cues[i:i+1]
                label = stats["risky"]
                ident = name+"."+str(i)
                groups.add(route, "full", history, label, ident)
                if old:
                    groups.add(route, "old", history, label, ident)
                if route in ("C0", "C1"):
                    groups.add(route, "vary_D_only", (b, key.c, key.s, key.h, i), label, ident)
                for flag in ("upstream_then_harm", "invisible", "hidden_on_day", "loop_down"):
                    if stats[flag]:
                        witnesses.setdefault((route, "X", flag), (name, i, out))
                if second and stats["upstream_then_harm"]:
                    witnesses.setdefault((route, "Y", "upstream_then_harm"), (name, i, out))
    if next(rows, None) is not None:
        raise ValueError("trailing records")

    summary = {}
    fields = ["n", *interpret(Result(*([0]*len(Result._fields))))]
    for k, v in counts.items():
        summary[k] = dict(v, **{f: pulses[k][f] for f in fields})
    out = {"second.csv": table(survey, ["route", "scope"]),
           "y_bills.csv": bills.export(),
           "novel.csv": table(novel, ["route", "model"]),
           "filter.csv": table(filter_stats, ["route", "scope"]),
           "isolated.csv": table(summary, ["route", "scope", "model"]),
           "ambiguity.csv": groups.export(),
           "witness.csv": csv_bytes([["route", "model", "test", "case", "n", *Result._fields],
                                     *([*k, name, i, *r] for k, (name, i, r) in
                                       sorted(witnesses.items()))])}
    for b in yrows:
        out["y_"+b+".csv"] = csv_bytes([header_y, *yrows[b]])
        out["fixed_"+b+".csv"] = csv_bytes([header_p, *matched[b]])
        out["single_"+b+".csv"] = csv_bytes([header_a, *actual[b]])
    return out


if __name__ == "__main__":
    src = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_x_*.csv")}
    save(inspect(src, 3), "dev")
