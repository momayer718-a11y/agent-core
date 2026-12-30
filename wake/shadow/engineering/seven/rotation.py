"""Ordinary cycles and the timing of work too long for the platform."""

from collections import Counter, defaultdict
import csv
from functools import lru_cache
import io
from pathlib import Path
from typing import NamedTuple

from memory import matching, members, short_rules
from plant import charge
from record import pretty
from splitsets import minimal


HERE = Path(__file__).resolve().parent
WIDTH = 4
N = 16
ALPHABET = (1 << N)-1
HEADER = "group wire offset stride schedule phase step force errors B R Z blind".split()


class Trace(NamedTuple):
    actions: int
    degree: int
    notice: int
    state: tuple

    def code(self):
        return f"{self.actions:x}.{self.degree}.{self.notice}"


@lru_cache(maxsize=32768)
def predict(label, fast, slow):
    basic = short_rules(WIDTH, fast, slow)
    degree = min(mask.bit_count() for mask in basic)
    bound = {"B": 2, "R": max(2, degree), "Z": degree}[label]
    if degree > bound:
        return 0, degree
    accept = ALPHABET
    for mask in range(N):
        if mask.bit_count() <= bound and any(b & mask == b for b in basic):
            supported = 0
            for y in members(slow):
                supported |= matching(WIDTH, y, mask)
            accept &= supported
    return accept, degree


def run(xs, wire, label, state=(0, 0, 0), force=0, hide=False):
    # Decisions use only the current contacts and earlier personal belt bills.
    anchor, fast, slow = state
    accept, k = predict(label, fast, slow)
    notice = action = 0
    for i, x in enumerate(xs):
        bit = 1 << i
        read = 1 << x
        separate = bool(accept & read) and not force & bit
        if separate:
            action |= bit
        duration = charge(int(bool(wire & read)), separate)[0]
        if separate or (hide and force & bit):
            continue
        if not anchor:
            anchor = duration
        if (fast | slow) & read:
            continue
        if duration > anchor:
            slow |= read
        else:
            fast |= read
        accept, k = predict(label, fast, slow)
        if k > 2 and not notice:
            notice = i+1
    return Trace(action, k, notice, (anchor, fast, slow))


def calendars():
    yield "none", -1, -1, 0
    for i in range(N):
        yield "single", i, -1, 1 << i
    for step in range(4):
        for phase in range(4):
            mask = sum(1 << (j*N+t) for j in range(4) for t in range(N)
                       if t % 4 == (phase+step*j) % 4)
            yield "rotate", phase, step, mask


def bill(n, q, actions):
    h = (actions & q).bit_count()
    w = (actions & ~q).bit_count()
    m = q.bit_count()-h
    s = 3*n+3*q.bit_count()
    total = (s-2*h+w, s-3*h+2*w, s+2*n-2*h+2*w)
    peak = (6, 6, 8) if m else (4 if actions else 3, 5 if w else 3, 7 if w else 6 if h else 5)
    return total, peak, (m, m+w, m+w)


def compare(n, q, action, other):
    """Same underlying jobs. Count individual losses before netting."""
    total, peak, late = bill(n, q, action)
    before, old_peak, old_late = bill(n, q, other)
    diff = action ^ other
    harm = (action ^ q) & diff
    help_count = diff.bit_count()-harm.bit_count()
    harmed_fast = (harm & ~q).bit_count()
    harmed_slow = (harm & q).bit_count()
    result = dict(cases=1, changed=diff.bit_count(), changed_cases=int(bool(diff)),
                  faster=help_count, slower=harm.bit_count(), clean=int(not harm))
    joint, worse = True, False
    for i in range(3):
        saving = before[i]-total[i]
        maximum = peak[i]-old_peak[i]
        extra = late[i]-old_late[i]
        loss = harmed_fast*(1, 2, 2)[i]+harmed_slow*(2, 3, 2)[i]
        for key, value in (("saving", saving), ("peak", maximum), ("late", extra),
                           ("loss", loss), ("gross", loss+saving)):
            result[key+str(i)] = value
        joint &= saving > 0 and maximum <= 0 and extra <= 0
        worse |= saving < 0 or maximum > 0 or extra > 0
    result.update(joint=int(joint), safe_joint=int(joint and not harm), worse=int(worse))
    return result


def measure(n, q, trace, force):
    a, degree, notice, _ = trace
    if a & force:
        raise ValueError("platform used for oversized work")
    correct = q & a
    misses = q & ~a
    errors = a & ~q
    last = ALPHABET << (n-N)
    unseen = ~((1 << notice)-1) if notice else 0
    totals = compare(n, q, a, 0)
    totals.update(jobs=n, hit=correct.bit_count(), wrong=errors.bit_count(),
                  missed=misses.bit_count(), compulsory=force.bit_count(),
                  locked_miss=(force & q).bit_count(), wrong_cases=int(bool(errors)),
                  end_wrong=(errors & last).bit_count(), end_missed=(misses & last).bit_count(),
                  perfect=int(not (a ^ q) & last), noticed=int(bool(notice)),
                  after_wrong=(errors & unseen).bit_count(),
                  after_miss=(misses & unseen & ~force).bit_count())
    totals["degree"+str(degree)] = 1
    return totals


def record_arm(counts, name, n, q, trace, force=0):
    counts[name].update(measure(n, q, trace, force))


def truth(xs, wire):
    return sum(1 << j for j, x in enumerate(xs) if (wire >> x) & 1)


def empty():
    return defaultdict(Counter)


def study():
    output = io.StringIO()
    log = csv.writer(output, lineterminator="\n")
    log.writerow(HEADER)
    ordinary, locked, paired = defaultdict(empty), defaultdict(empty), defaultdict(empty)
    phase_counts = defaultdict(Counter)
    error_sets = []
    for group in ("held", "outside"):
        with (HERE/(group+".csv")).open() as f:
            for row in csv.DictReader(f):
                w, offset, stride = (int(row[k]) for k in ("wire", "offset", "stride"))
                initial = [int(c, 16) for c in row["inputs"]]
                unit = initial[2:18]
                work = initial+unit
                q = truth(work, w)
                original = [run(work, w, rule) for rule in ("B", "R", "Z")]
                if original[0].actions & ((1 << 34)-1) != int(row["B"], 16):
                    raise ValueError("changed original decision")
                for rule, trace in zip(("B", "R", "Z"), original):
                    record_arm(ordinary[group], rule, len(work), q, trace)
                log.writerow([group, w, offset, stride, "ordinary", -1, -1, "0", "0",
                              *(tr.code() for tr in original), ""])
                # Use only the two already observed laps to select this stratum.
                if group != "outside" or not int(row["B"], 16) & ~int(row["stopped"], 16):
                    continue
                old = run(initial, w, "B")
                if old.degree > 2:
                    continue
                if old != run(initial, w, "R"):
                    raise ValueError("different initial histories")
                extension = unit*6
                n = len(extension)
                q = truth(extension, w)
                unchanged = run(extension, w, "R", old.state)
                error = unchanged.actions & ~q & ALPHABET
                error_sets.append(list(members(error)))
                for schedule, phase, step, force in calendars():
                    key = "step"+str(step) if schedule == "rotate" else schedule
                    block = run(extension, w, "B", old.state, force)
                    repair = run(extension, w, "R", old.state, force)
                    blind = run(extension, w, "R", old.state, force, True)
                    log.writerow(["silent", w, offset, stride, schedule, phase, step,
                                  format(force, "x"), format(error, "x"),
                                  block.code(), repair.code(), "", blind.code()])
                    for label, trace in (("B", block), ("R", repair), ("blind", blind)):
                        record_arm(locked[key], label, n, q, trace, force)
                    for label, new, ref in (("physical", blind, unchanged),
                                            ("receipt", repair, blind),
                                            ("blocked", block, blind),
                                            ("combined", repair, unchanged)):
                        paired[key][label].update(compare(n, q, new.actions, ref.actions))
                    p = phase_counts[key+"_"+str(phase)]
                    p["cases"] += 1
                    p["touched"] += int(bool(force & (unchanged.actions & ~q)))
                    p["detected"] += int(bool(repair.notice))
                    p["recovered"] += int((repair.actions >> (n-N)) == (q >> (n-N)))
    covers = {str(m): minimal(m, [sorted({j % m for j in e}) for e in error_sets])
              for m in (4, 8)}
    summary = dict(ordinary=ordinary, locked=locked, paired=paired)
    evidence = dict(schedules=phase_counts, covers=covers,
                    error_positions=dict(Counter(map(len, error_sets))))
    return {"turns.csv": output.getvalue(), "rotated.json": pretty(summary),
            "witnesses.json": pretty(evidence)}


if __name__ == "__main__":
    print(study()["witnesses.json"], end="")
