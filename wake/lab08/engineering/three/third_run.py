"""Routine neighbouring work can realign a meter. No special test request."""

from itertools import product
import json

from frontier import limits
from grade import grade
from rig import QUERIES, Rig, csv_text
from second_run import recode
from trial import ROOT, run_batch
from variety import COLUMNS


CONDITIONS = ("quiet", "physical", "meter", "stuck")
POLICIES = (*COLUMNS[:4], "known", "reply")


class Coupled(Rig):
    def __init__(self, world, site, condition, direction):
        super().__init__(world, start=(1, 3, 0, 1), site=site, cut=2,
                         mode="meter" if condition == "stuck" else condition)
        self.engaged = condition != "stuck"
        self.link = (site + direction) % 3

    def snapshot(self):
        return recode(super().snapshot())

    def release(self, q):
        product_code, _ = super().release(q)
        # The event is last at close 2. Later ordinary movements work the link.
        if self.tick > self.cut and self.engaged and q == self.link:
            self.meter[self.site] = self.real[self.site]
        return product_code, self.snapshot()


def factor(entries, patterns):
    groups = {}
    for wire, trace in entries:
        key = trace.order, trace.site, wire
        group = groups.setdefault(key, {})
        if trace.mode in group:
            raise ArithmeticError("duplicate schedule")
        group[trace.mode] = trace
    if len(groups) != 4374:
        raise ArithmeticError("incomplete schedules")
    rows = [["order", "site", "direction", "normal", "shifted", "old", "faulty", *CONDITIONS]]
    for (order, site, wire), group in sorted(groups.items()):
        normal = group["quiet"]
        shifted = group["physical"]
        link = QUERIES[(QUERIES.index(site) + wire) % 3]
        reset = order.find(link, 2)
        point = reset + 1 if reset >= 0 else 9
        row = [order, site, wire, "/".join(normal.closed), "/".join(shifted.closed),
               normal.proposed, shifted.outcomes]
        for condition in CONDITIONS:
            trace = group[condition]
            if condition == "quiet":
                states = normal.closed
            elif condition == "meter":
                states = shifted.closed[:point] + normal.closed[point:]
            else:
                states = shifted.closed
            returned = shifted.outcomes if condition == "physical" else normal.proposed
            if (trace.closed != states or trace.openings != states[:-1]
                    or trace.outcomes != returned or trace.proposed != normal.proposed):
                raise ArithmeticError("incorrect refactoring of traces")
            row.append(patterns.setdefault(trace.masks, len(patterns)))
        rows.append(row)
    return csv_text(rows)


def for_grading(entries):
    """The informed column is selected by the preassigned wire, never by outcome."""
    result = []
    for wire, trace in entries:
        oracle = trace.masks[4 if wire == 1 else 5]
        masks = (*trace.masks[:4], oracle, trace.masks[6])
        result.append(trace._replace(masks=masks))
    return result


def rebuild():
    rules = json.loads((ROOT / "extended.json").read_text(encoding="utf-8"))["coded"]
    patterns = {}
    files, traces = {}, {}
    stamps = [["world", "mode", "direction", "index", "phase", "batch", "check"]]
    ceilings = [["world", "family", "wiring", "cost_unit", "gain_unit",
                 "contexts", "first_losses", "correct_at_risk"]]
    for world, rule in sorted(rules.items()):
        entries = []
        for mode in CONDITIONS:
            for wire in (-1, 1):
                cases = [("ca" + "".join(word), site, 2, mode)
                         for word in product(QUERIES, repeat=6) for site in QUERIES]
                rigs = [Coupled(world, QUERIES.index(site), mode, wire) for _, site, _, _ in cases]
                logs, marks = run_batch("variety.py", rule, cases, rigs, len(COLUMNS))
                entries.extend((wire, log) for log in logs)
                for i, mark in enumerate(marks):
                    phase = "start" if i == 0 else "ask" if i % 2 else "see"
                    stamps.append([world, mode, wire, i, phase, len(cases), mark])
        files["eight_" + world + ".csv"] = factor(entries, patterns)
        traces[world] = for_grading(entries)
        ceilings.extend(limits(world, entries))
    files["variety_patterns.csv"] = csv_text([["number", *COLUMNS]] +
                                             [[i, *key] for key, i in patterns.items()])
    files["eight_scores.csv"] = grade(traces, POLICIES)
    files["eight_marks.csv"] = csv_text(stamps)
    files["limits.csv"] = csv_text(ceilings)
    return files


if __name__ == "__main__":
    result = rebuild()
    for name in ("eight_scores.csv", "limits.csv"):
        print(result[name], end="")
