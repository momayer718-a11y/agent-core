"""Three ordinary shifts. Both local and exterior machines retain their state."""

from collections import Counter
from itertools import product
import sys

from experiment import experiment, output
from plant import ENGINES, Plant, change, deliver
from score import require

MODES = ("base", "extra", "short")


class Shifts(Plant):
    def __init__(self, engine, gate, word, order, h, exterior, mode):
        super().__init__(engine, 4 if exterior else gate, order, word)
        self.g = gate
        self.h = h
        self.mode = mode
        self.other = [0, 0]

    def job(self, i):
        p = i % 12
        return (1, self.start, 0, 1)[p] if p < 4 else int(self.mode == "short")

    def shared(self, i):
        return self.word[i % 12] if i % 12 < 4 else (0, 0)

    def demand(self, i):
        block, p = divmod(i, 12)
        b = list(self.shared(i))
        if self.mode != "base":
            if block == 1 and p in (0, 1):
                b[self.h ^ p] += 1
            if block == 2 and p in (0, 2):
                b[self.h ^ (p // 2)] += 3
        return b

    def outside(self, i, q, idle, demand):
        lag = deliver(self.g, idle + self.other[0], idle + self.other[1], idle)
        for side, extra in enumerate(self.shared(i)):
            self.other[side] = change(self.engine, self.other[side], extra, q)
        return lag


def schedule(engine, mode):
    for word in product(((0, 0), (2, 0), (0, 2)), repeat=4):
        for order in (0, 1):
            for h in range(1 if mode == "base" else 2):
                for gate in range(4):
                    for exterior in (False, True):
                        yield Shifts(engine, gate, word, order, h, exterior, mode)


def detail(batches):
    counts = {name: Counter() for name in ("direct", "exterior")}
    examples = {}
    same, n = 0, 0
    for batch in batches:
        codes = batch["codes"]
        for j, (gate, clock, _, rows) in enumerate(batch["tracks"]):
            idx = batch["start"] + j
            group = "exterior" if gate == 4 else "direct"
            stats = counts[group]
            stats["runs"] += 1
            if gate != 4:
                baseline = rows
            else:
                n += 1
                require(all(x[:5] == y[:5] for x, y in zip(baseline, rows)), "changed local work")
                same += all(x[:7] == y[:7] for x, y in zip(baseline, rows))
            stats["start_with_residue"] += any(max(rows[k][3:5]) > 4 for k in (12, 24))
            stats["nonperiodic_durations"] += any(rows[k][5] != rows[k % 12][5] for k in range(12, 36))
            refused = False
            for i, row in enumerate(rows, 1):
                notice = codes[row[-1]]
                code = notice[9 + row[0]]
                if not notice[0] & 16:
                    refused = True
                stats["local_impact_identified"] += code >= 0 and (code % 4) != 0 and code % 4 == row[7]
                stats["nonempty_wrong"] += code >= 0 and (code % 4) != 0 and code % 4 != row[7]
                stats["conflict_requests"] += notice[0] == 0
                stats["wrong_joint_decision"] += code >= 0 and code != row[7] + 4 * (row[5] > 5)
                for key, at in zip(("T", "F"), clock[:2]):
                    if at == i:
                        stats[key] += 1
                        ok = code >= 0 and code % 4 != 0 and code % 4 == row[7]
                        stats["nonempty_exact_" + key] += ok
                        stats["wrong_" + key] += code >= 0 and code % 4 != row[7]
                        if ok and key not in examples:
                            examples[key] = dict(index=idx, position=i, gate=gate, vote=code, observation=row[:9],
                                                 hypotheses=notice[0])
                if code >= 0 and code % 4 != row[7] and "error" not in examples:
                    examples["error"] = dict(index=idx, position=i, gate=gate, vote=code,
                                             observation=row[:9], hypotheses=notice[0])
            stats["period_ruled_out"] += refused
    return dict(cohorts=counts, pairs=n, identical=same, examples=examples)


def measure(engine, mode):
    require(engine in ENGINES and mode in MODES, "shift choice")
    result, records = experiment(engine, schedule(engine, mode), worker="periodic.py", length=36)
    require(result["groups"]["all"]["runs"] == (1296 if mode == "base" else 2592), "shift grid")
    result["detail"] = detail(records)
    return result, records


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("supply engine and shift condition")
    output(*measure(*sys.argv[1:3]), sys.argv[3:])
