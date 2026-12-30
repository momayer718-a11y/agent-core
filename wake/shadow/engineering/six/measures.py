"""Scoring and development runs. No counters are returned to the workers."""

from collections import Counter, defaultdict
import csv
import io
import json

from line import cases, first, run
from local import Keep, Timing


CASE = "period prior heat shift focus early"
ROW = ("arm edit x y bill peer read old clue seen split stop back effect gain "
       "save0 save1 peak0 peak1 late0 late1 lost saved joint harm clean")
TOTAL = ("runs early old_change last_change visible split stops wrong missed back "
         "gain joint harm clean clean_joint save0 save1 peak0 peak1 late0 late1 lost saved")
EDITS = ("", "hide", "swap", "hidecue", "swapcue")


def table(header, rows):
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\n").writerow
    write(header.split())
    write.writerows(rows)
    return out.getvalue()


def pretty(x):
    return json.dumps(x, sort_keys=True, indent=2) + "\n"


def tape(values):
    return "".join("-" if x is None else str(x) for x in values)


def amounts(result, d):
    return [r[3]-r[0] for r in result.rows[d]]


def compare(ref, actual, focus):
    changes, pair = [], []
    for d in (focus, 1-focus):
        a, b = amounts(ref, d), amounts(actual, d)
        changes.append([x-y for x, y in zip(a, b, strict=True)])
        pair.append((sum(a)-sum(b), max(b)-max(a),
                     sum(x > 7 for x in b)-sum(x > 7 for x in a)))
    joint = all(s > 0 and p <= 0 and l <= 0 for s, p, l in pair)
    harm = any(s < 0 or p > 0 or l > 0 for s, p, l in pair)
    loss = sum(max(0, -x) for row in changes for x in row)
    saved = sum(max(0, x) for row in changes for x in row)
    effect = first(a or b for a, b in zip(*changes))
    gain = first(max(a, b) > 0 for a, b in zip(*changes))
    return (effect, gain, pair[0][0], pair[1][0], pair[0][1], pair[1][1],
            pair[0][2], pair[1][2], loss, saved, int(joint), int(harm), int(loss == 0))


def paired(c, algorithms):
    """Construct both external alternatives, holding the focal calendar fixed."""
    other = c._replace(shift=1-c.shift)
    refs = [run(x, Keep) for x in (c, other)]
    direct = [run(x, "now") for x in (c, other)]
    cue = first(x != y for x, y in zip(refs[0].read[c.focus], refs[1].read[c.focus]))
    early = 6+c.early.index("1") if "1" in c.early else 0
    yield "now", 0, cue, *direct, refs[0]
    yield "keep", 0, cue, *refs, refs[0]
    yield "habit", 0, cue, *refs, direct[0]
    flat = run(c._replace(early="0"*len(c.early)), Keep)
    yield "natural", 0, cue, *refs, flat
    yield "stop", 0, cue, run(c, "stop"), run(other, "stop"), refs[0]
    for label, policy in algorithms:
        for edit in EDITS:
            at = (cue if edit.endswith("cue") else early) if edit else 0
            how = edit.removesuffix("cue")
            yield (label+edit, at, cue, run(c, policy, at, how),
                   run(other, policy, at, how), refs[0])


def record(c, label, target, cue, p, q, ref):
    d = c.focus
    acts = [t[1] for t in p.rows[d]]
    peer = [t[1] for t in p.rows[1-d]]
    bill = [t[3]-t[2] for t in p.rows[d]]
    theirs = [t[3]-t[2] for t in p.rows[1-d]]
    clue = first(a != b for a, b in zip(p.read[d], q.read[d]))
    seen = clue+1 if 0 < clue < len(acts) else 0
    split = first(a != b[1] for a, b in zip(acts, q.rows[d]))
    if split and (not seen or split < seen):
        raise ValueError("unsupported action split")
    stop = first(i >= 5 and acts[2] and not w for i, w in enumerate(acts))
    back = first(stop and i > stop and w for i, w in enumerate(acts, 1))
    return (*c, label, target, tape(acts), tape(peer), tape(bill), tape(theirs), tape(p.read[d]),
            cue, clue, seen, split, stop, back, *compare(ref, p, d))


def add(total, row):
    r = dict(zip((CASE+" "+ROW).split(), row, strict=True))
    total["runs"] += 1
    total["early"] += "1" in r["early"]
    total["old_change"] += r["old"] != 0
    total["last_change"] += r["old"] == 11
    total["visible"] += r["seen"] != 0
    for name in ("split", "back", "gain"):
        total[name] += r[name] != 0
    total["stops"] += r["stop"] != 0
    total["wrong"] += bool(r["stop"] and not r["shift"])
    total["missed"] += bool(not r["stop"] and r["shift"])
    total["clean_joint"] += bool(r["joint"] and r["clean"])
    for name in "joint harm clean save0 save1 peak0 peak1 late0 late1 lost saved".split():
        total[name] += r[name]


def evaluate(stream, algorithms, visit=None):
    records = []
    totals = defaultdict(Counter)
    for c in stream:
        for trial in paired(c, algorithms):
            data = record(c, *trial)
            add(totals[c.period, c.prior, c.heat, c.shift, trial[0]], data)
            records.append(data)
            if visit is not None:
                visit(c, data, trial)
    return table(CASE+" "+ROW, records), totals


def aggregate(totals):
    return table("period prior heat shift arm "+TOTAL,
                 ((*k, *(v[name] for name in TOTAL.split())) for k, v in sorted(totals.items())))


def develop():
    calendars = ["000000"] + ["0"*i+"1"+"0"*(5-i) for i in range(6)]
    examples = {}
    def keep_example(c, data, trial):
        if c.early == "010000" and c.focus == 0 and trial[0] == "A":
            examples[str(c.heat)+str(c.shift)] = dict(rows=trial[3].rows, seen=trial[3].read,
                                                      other=trial[4].rows)
    log, totals = evaluate(cases([16], [0], range(2), calendars), [("A", Timing)], keep_example)
    return {"dev.csv": log, "dev_totals.csv": aggregate(totals), "example.json": pretty(examples)}


if __name__ == "__main__":
    print(develop()["dev_totals.csv"], end="")
