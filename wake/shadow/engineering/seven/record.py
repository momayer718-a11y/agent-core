"""Paired costs, history interventions and compact lossless decision records."""

from collections import Counter
import csv
import io
import json

from memory import Worker
from plant import arrivals, play, scenes, wirings


CONTROLS = ("keep", "lift", "ever", "raw", "exact", "one")
EDITS = ("", "_drop", "_swap", "_reverse")
LIMITS = (4, 4, 6)


def pretty(data):
    return json.dumps(data, indent=2, sort_keys=True)+"\n"


def first(bits, size):
    return (bits & -bits).bit_length()-1 if bits else size


def points(xs, stopped, trial, reference):
    n, cycle = len(xs), (len(xs)-2)//2
    all_jobs = (1 << n)-1
    action = trial.actions
    hit, wrong, skip = action & stopped, action & ~stopped, stopped & ~action
    fresh = sum(1 << j for j in range(2, 2+cycle) if xs[j])
    start = first(action, n)
    after = all_jobs & ~((1 << (start+1))-1)
    middle = (all_jobs >> 1) & ~1
    solo = action & ~(action << 1) & ~(action >> 1) & middle
    clear = solo & hit & ~(stopped << 1) & ~(stopped >> 1)
    back = action & ~(action >> 1) & (all_jobs >> 1)
    unknown = sum(1 << j for j, mark in enumerate(trial.reasons) if mark in "UDC")
    reuse = same_error = 0
    for i in range(2, 2+cycle):
        if (wrong >> i) & (wrong >> (i+cycle)) & 1:
            same_error += 1
        if (hit >> i) & (hit >> (i+cycle)) & 1:
            between = ((1 << (i+cycle))-1) ^ ((1 << (i+1))-1)
            reuse += bool(between & ~(action | stopped))
    p = dict(scenes=1, jobs=n, opportunities=stopped.bit_count(), none=int(not stopped),
             used=action.bit_count(), active=int(bool(action)), hit=hit.bit_count(),
             wrong=wrong.bit_count(), skipped=skip.bit_count(),
             error=int(bool(wrong)), repeated_wrong=same_error, trapped=int(bool(same_error)),
             new=fresh.bit_count(), novel_hit=(fresh & hit).bit_count(),
             novel_wrong=(fresh & wrong).bit_count(), transfer=int(bool(fresh & hit)),
             new_unknown=(fresh & unknown).bit_count(), seen_unknown=(~fresh & unknown & ~3).bit_count(),
             initial_unknown=(unknown & 3).bit_count(),
             before_skip=(skip & ((1 << start)-1)).bit_count(), first_good=(hit >> start) & 1,
             first_bad=(wrong >> start) & 1, later_good=(hit & after).bit_count(),
             later_bad=(wrong & after).bit_count(), later_skip=(skip & after).bit_count(),
             single=solo.bit_count(), isolated_good=clear.bit_count(), returned=back.bit_count(),
             reused=reuse, recurrence=int(bool(reuse)), end=action >> (n-1),
             no_next_clue=(skip >> (n-1)) & 1)
    for mark in "FSUDC":
        p["view_"+mark] = trial.reasons.count(mark)
    improves = clean = True
    worse = False
    for k, (baseline, actual, limit) in enumerate(zip(zip(*reference.costs), zip(*trial.costs),
                                                       LIMITS, strict=True)):
        gain = sum(baseline)-sum(actual)
        peak = max(actual)-max(baseline)
        late = sum(x > limit for x in actual)-sum(x > limit for x in baseline)
        lost = sum(max(0, a-b) for a, b in zip(actual, baseline, strict=True))
        improves &= gain > 0 and peak <= 0 and late <= 0
        clean &= not lost
        worse |= gain < 0 or peak > 0 or late > 0
        for name, value in (("saving", gain), ("peak", peak), ("late", late),
                            ("lost", lost), ("total", sum(actual))):
            p[name+str(k)] = value
    p.update(joint=int(improves), clean=int(clean), worse=int(worse),
             safe_joint=int(clean and improves), safe_transfer=int(clean and bool(fresh & hit)))
    return p


def evaluate(width, wires, learners, worker):
    output = io.StringIO()
    log = csv.writer(output, lineterminator="\n")
    arms = CONTROLS+tuple(base+edit for base in learners for edit in EDITS)
    header = ["width", "wire", "offset", "stride", "inputs", "stopped", *arms]
    for base in learners:
        header.extend((base+"_view", base+"_receipts", base+"_edit"))
    log.writerow(header)
    counts = {a: Counter() for a in arms}
    for case in scenes(width, wires):
        xs = arrivals(case)
        stopped = sum(((case.wire >> x) & 1) << j for j, x in enumerate(xs))
        jobs = {name: play(case, worker(width, name)) for name in arms}
        row = [*case, "".join(format(x, "x") for x in xs), format(stopped, "x")]
        for name, run in jobs.items():
            row.append(format(run.actions, "x"))
            p = points(xs, stopped, run, jobs["keep"])
            if run.edit:
                before, _, _ = run.edit
                original = jobs[name.split("_")[0]].actions
                if first(original, len(xs)) != before or (original ^ run.actions) & ((1 << before)-1):
                    raise ValueError("intervention reached the past")
                p.update(edited=1, immediate=int(not ((run.actions >> before) & 1)),
                         any_change=int(run.actions != original))
            counts[name].update(p)
        for base in learners:
            if len({jobs[base+edit].edit for edit in EDITS[1:]}) != 1:
                raise ValueError("different edit location")
            row.extend((jobs[base].reasons, jobs[base].readings,
                        ".".join(map(str, jobs[base+"_drop"].edit))))
        log.writerow(row)
    return output.getvalue(), counts


def development():
    log, totals = evaluate(3, wirings(3), ("M",), Worker)
    return {"dev.csv": log, "dev_totals.json": pretty(totals)}


if __name__ == "__main__":
    print(development()["dev_totals.json"], end="")
