"""What evidence remains after taking the precaution?"""

from collections import Counter, defaultdict
from itertools import product

import bench
import field
import refined
import trials
import worker


class Renew(refined.Guard):
    """Same eligibility as B. Only a new immediate receipt replenishes credit."""

    def __init__(self, limit):
        super().__init__()
        self.limit = limit
        self.credit = 0

    def arrival(self, now):
        super().arrival(now)
        self.wait = int(bool(self.slot) and self.credit > 0)
        return self.wait

    def returned(self, now):
        self.previous = now - self.last
        if self.slot:
            if self.wait:
                self.credit -= 1
            else:
                self.credit = self.limit if self.previous > 3 else 0


POLICIES = {"erase": worker.erased, "blind": worker.blind,
            "wrongB": refined.wrong, "gate": refined.always,
            "B": refined.Guard, "R1": lambda: Renew(1), "R3": lambda: Renew(3)}
PRIMARY = ("B", "R1", "R3")
ORDER = ("now", "fixed", *POLICIES, *(stem+arm for arm in PRIMARY for stem in ("shift", "slot")))


def series(times):
    values = {}
    for bit, name in enumerate(("now", "fixed")):
        values[name] = field.run("power", times, fixed=field.constant_plan(len(times[0]), bit))
    for arm, make in POLICIES.items():
        values[arm] = field.run("power", times, make=make)
    for arm in PRIMARY:
        values["shift"+arm] = field.run("power", times, fixed=field.shift(values[arm]))
        values["slot"+arm] = trials.within("power", times, values[arm])
    return values


def tail(z, owner):
    u = "0101" + "01"*12
    v = "1111" + "".join("1"+b for b in z)
    return (v, u) if owner else (u, v)


def jobs():
    for d, z in product(range(2), field.calendars(12)):
        u, v = tail(z, d)
        yield "tail"+str(d), z, (field.arrivals(u)[:28], field.arrivals(v)[:28])
    for n in range(1, 7):
        for u, v in product(field.calendars(n), repeat=2):
            yield "cycle"+str(n), u+v, (field.arrivals(u), field.arrivals(v))


def record(result, baseline):
    return {"actions": result.actions, "elapsed": result.elapsed, "base": baseline.elapsed,
            "saved": [sum(old)-sum(new) for old, new in zip(baseline.elapsed, result.elapsed)]}


class Observations:
    """Group by exact local histories for one fixed focal calendar."""

    def __init__(self):
        self.groups = {}
        self.before = [defaultdict(Counter) for _ in range(12)]

    def add(self, z, d, result, joint):
        # Arrival times of this owner are identical throughout this family.
        paid = result.elapsed[d]
        acts = result.actions[d]
        for j, bit in enumerate(z):
            i = 5+2*j
            self.before[j][acts[:i], paid[:i]][bit] += 1
        entry = self.groups.setdefault((acts, paid), [0, set(), set()])
        entry[0] += 1
        entry[1].add(joint)
        entry[2].add("".join(b for b, w in zip(z, acts[5::2]) if not w))

    def describe(self):
        histogram = Counter()
        ambiguous = wrong_size = changed_read = 0
        for (acts, _), (n, outcomes, bits) in self.groups.items():
            direct = 12-sum(acts[5::2])
            histogram[str(direct)] += 1
            ambiguous += len(outcomes) > 1
            wrong_size += n != 2**(12-direct)
            changed_read += len(bits) != 1
        return dict(classes=len(self.groups), direct=histogram, mixed_joint_classes=ambiguous,
                    wrong_size=wrong_size, ambiguous_direct_bits=changed_read,
                    prefix_classes=[len(x) for x in self.before],
                    best_correct=[sum(max(t.values()) for t in x.values()) for x in self.before])


def study():
    lines, evidence = [], {}
    scores = defaultdict(lambda: defaultdict(Counter))
    histories = {(d, a): Observations() for d in range(2) for a in PRIMARY}
    exceptions = Counter()
    for name, code, times in jobs():
        group = series(times)
        original = group["now"]
        row = [name, code]
        for arm, result in group.items():
            stats = bench.evaluate(original, result)[0]
            scores[name][arm].update(stats)
            row.extend(map(bench.encode, result.actions))
            if arm not in PRIMARY:
                continue
            if name.startswith("tail"):
                d = int(name[-1])
                histories[d, arm].add(code, d, result, stats["joint"])
                exceptions["peer_waits"] += sum(result.actions[1-d])
                if arm == "B":
                    s = [sum(a)-sum(b) for a, b in zip(original.elapsed, result.elapsed)]
                    exceptions["wrong_savings"] += s[d] != 3*code.count("1")-12 or s[1-d] != 3*code.count("1")
                if d == 0 and len(set(code)) == 1:
                    evidence["tail_"+code[0]+"_"+arm] = record(result, original)
            else:
                if stats["hurt"] and "first_harm_"+arm not in evidence:
                    evidence["first_harm_"+arm] = dict(size=name, calendars=code,
                                                       **record(result, original))
                if name == "cycle6" and code == "010101101110":
                    evidence["prediction_"+arm] = record(result, original)
        lines.append(row)
    partitions = {str(d)+"_"+a: h.describe() for (d, a), h in histories.items()}
    report = dict(totals=scores, examples=evidence, partitions=partitions, exceptions=exceptions)
    header = "family code " + " ".join(a+s for a in ORDER for s in ("_x", "_y"))
    return {"partitions.csv": bench.csv_text(header, lines), "boundary.json": bench.nice(report)}


if __name__ == "__main__":
    print(study()["boundary.json"], end="")
