"""Remove period assumptions and test the direction of cross-context recovery."""

from collections import Counter, defaultdict
from itertools import product

from cross import Transfer
import ledger
import world

STEM = "1010"
START = world.WARM+len(STEM)
RULES = ("type", "forward", "reverse", "both", "mask_forward", "mask_reverse", "mask_both",
         "lock", "keep")
MEASURES = ("runs none early ordinary terminal changed moves more_than_one "
            "first_slower first_faster w_lost p_lost clean_both harmed").split()
INFO = "case A B lead band first source".split()+list(RULES)+[r+"_change" for r in RULES[1:]]


def generated(stage):
    length = {"dev": 4, "test": 6}[stage]
    words = ["".join(bits) for bits in product("01", repeat=length)]
    for i, (a, b, leader) in enumerate(product(words, words, (0, 1))):
        yield world.JobSet(i, leader, 0, 0, 0, 0, STEM+a, STEM+b)


def execute(c, linked, policy, times):
    people = [Transfer(policy), Transfer(policy)]
    trace = []
    for i, (arrival, coupled) in enumerate(zip(times, linked, strict=True)):
        waits = [actor.decide(arrival[s]-times[0][s]) for s, actor in enumerate(people)]
        durations = world.service(c.lead, arrival, waits, coupled)
        trace.append(world.pack(c.lead, waits, durations))
        for s, actor in enumerate(people):
            assert arrival[s]+waits[s]+durations[s] < 10*(i+1)-1
            actor.receive(durations[s])
    return "".join(trace)


def trial(c, rejoin):
    a, b = c.A[len(STEM):], c.B[len(STEM):]
    band = "burst" if "11" in a or "11" in b else "spaced"
    links = [True]*world.WARM+[False]*len(STEM)+[rejoin]*len(a)
    times = world.dates(c)
    traces = {m: execute(c, links, m, times) for m in RULES}
    for m, line in traces.items():
        assert line[:START] == ("0EGGGGGGG" if m == "keep" else "0EGGGGGG0")
        if m.startswith("mask_"):
            assert line == traces["type"]
    ref = world.unpack(traces["type"][START:])
    at = next((i for i, row in enumerate(ref) if row[1] > 1), -1)
    w = (b, a)[c.lead]
    where = "none" if at < 0 else ("early" if w[at] == "1" else "ordinary")
    row = [c.case, a, b, c.lead, band, at, where, *traces.values()]
    effects = {}
    for m in RULES[1:]:
        after = world.unpack(traces[m][START:])
        changes = [i for i, (x, y) in enumerate(zip(ref, after, strict=True)) if x[0] != y[0]]
        j = changes[0] if changes else -1
        row.append(j)
        scores = ledger.score(traces["type"], traces[m])
        effects[m] = dict(runs=1, none=at < 0, early=where == "early", ordinary=where == "ordinary",
                          terminal=at == len(w)-1, changed=j >= 0, moves=len(changes),
                          more_than_one=len(changes) > 1,
                          first_slower=j >= 0 and sum(after[j][:2]) > sum(ref[j][:2]),
                          first_faster=j >= 0 and sum(after[j][:2]) < sum(ref[j][:2]),
                          w_lost=scores["slowW"] > 0, p_lost=scores["slowP"] > 0,
                          clean_both=scores["cleanBoth"], harmed=scores["harmed"])
    return row, traces, effects


def opposite(rows):
    """First matched pair differing only in the peer's second advance.

    Require opposite individual preferences and opposite signs in total cost.
    This is a post hoc display rule and adds no observations.
    """
    pool = defaultdict(dict)
    for row in rows:
        r = dict(zip(INFO, row, strict=True))
        if r["lead"] or r["source"] != "early" or r["first"] != 0 or r["B"][1] != "0":
            continue
        score = ledger.score(r["type"], r["forward"])
        if score["both"] or score["harmed"]:
            index = (r["B"], r["A"][2:])
            pool[index][r["A"][1]] = r
    for pair in pool.values():
        if sorted(pair) == ["0", "1"]:
            saved = ledger.score(pair["0"]["type"], pair["0"]["forward"])
            lost = ledger.score(pair["1"]["type"], pair["1"]["forward"])
            if saved["both"] and lost["net"] < 0 and lost["harmed"]:
                return pair
    return {}


def outputs(stage):
    source = list(generated(stage))
    prefix = "transfer_"+stage+"_"
    result = {}
    measures, timing = defaultdict(Counter), defaultdict(Counter)
    for wire in ("rejoin", "stay"):
        rows = []
        for c in source:
            row, traces, changes = trial(c, wire == "rejoin")
            rows.append(row)
            for group in ("all", row[4]):
                for m in RULES:
                    for scope, index in (("all", 0), ("suffix", START)):
                        ledger.put(measures, (wire, group, scope, m),
                                   traces["type"][index:], traces[m][index:])
                    if m != "type":
                        timing[wire, group, m].update(changes[m])
        result[prefix+wire+".csv"] = ledger.csv_text(INFO, rows)
        if wire == "rejoin":
            result[prefix+"pair.json"] = ledger.readable(opposite(rows))
    result[prefix+"scores.csv"] = ledger.summary("wire group scope method", ledger.SCORES, measures)
    result[prefix+"events.csv"] = ledger.summary("wire group method", MEASURES, timing)
    return result
