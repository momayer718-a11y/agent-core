"""Fit an observation rule and commit holds. No simulator or scoring imports.

A sample for one lane is ('x' or 'y', event tick, arrival tick, bit).
The engine receives only frozen rules and actual arrivals, never device names,
future messages, hidden state, interventions or outcome labels.
"""

from functools import lru_cache
from itertools import combinations, product
import json
import sys

from asof import snapshot

METHODS = ("rank", "latest", "row", "partial", "joint")
KEYS = ("source", "tick", "seen", "value")


def learn(xs, ys, answers):
    """Infer the smallest fully covered total function of up to three inputs."""
    if len(xs) != len(ys)+2 or not ys:
        raise ValueError("unaligned training inputs")
    labels = set(answers)
    proposal = next(iter(labels)) if len(labels) == 1 else None
    for size in range(4):
        for offsets in combinations(range(3), size):
            by_key = {}
            for r, out in enumerate(ys, 2):
                key = sum(xs[r-lag] << j for j, lag in enumerate(offsets))
                by_key.setdefault(key, set()).add(out)
            if len(by_key) == 1 << size and all(len(v) == 1 for v in by_key.values()):
                table = [next(iter(by_key[i])) for i in range(1 << size)]
                return {"proposal": proposal, "offsets": list(offsets), "table": table}
    raise ValueError("no complete deterministic rule")


def fit(old):
    return [learn(*lane) for lane in old]


def contradiction(offsets, table, xs, ys, partial=False):
    """Compare observed Y to the possible old outputs of each individual row."""
    for r, bit in ys.items():
        given = [xs.get(r-lag) for lag in offsets]
        if not partial and None in given:
            continue
        inputs = [((0, 1) if v is None else (v,)) for v in given]
        if all(table[sum(v << k for k, v in enumerate(assignment))] != bit
               for assignment in product(*inputs)):
            return True
    return False


def impossible(offsets, table, xs, ys):
    """Recognize prefixes admitting no shared filling of missing X bits."""
    # State contains the last two possible X bits in most-recent-first order.
    states = {(0, 0)}
    for r in range(1, max(ys, default=0)+1):
        choices = (xs[r],) if r in xs else (0, 1)
        following = set()
        for recent, earlier in states:
            for x in choices:
                if r in ys:
                    word = (x, recent, earlier)
                    key = sum(word[lag] << j for j, lag in enumerate(offsets))
                    if table[key] != ys[r]:
                        continue
                following.add((x, recent))
        if not following:
            return True
        states = following
    return False


@lru_cache(maxsize=32768)
def checks(offsets, table, history):
    # History is already filtered by arrival and sorted by (seen, tick, source).
    rows = [dict(zip(KEYS, row)) for row in history]
    now = snapshot(rows, history[-1][2]+1)
    xs, ys = {}, {}
    for src, tick, _, value in history:
        col = xs if src == "x" else ys
        col[(tick-2)//3] = value
    if not ys:
        return (False,)*len(METHODS)
    last = now["y"]
    newest = {(last["tick"]-2)//3: last["value"]}
    # Negative control: pretend arrival rank within a column is its true index.
    assumed_x = dict(enumerate(xs.values(), 1))
    assumed_y = dict(enumerate(ys.values(), 3))
    return (contradiction(offsets, table, assumed_x, assumed_y),
            contradiction(offsets, table, xs, newest),
            contradiction(offsets, table, xs, ys),
            contradiction(offsets, table, xs, ys, partial=True),
            impossible(offsets, table, xs, ys))


class Observer:
    def __init__(self, rules, count):
        self.rules = [(tuple(r["offsets"]), tuple(r["table"])) for r in rules]
        self.history = [[[] for _ in rules] for _ in range(count)]
        self.held = [[0]*len(METHODS) for _ in range(count)]
        self.before = 0

    def receive(self, cutoff, arrivals):
        if cutoff <= self.before:
            raise ValueError("cutoffs must strictly increase")
        changed = set()
        for stream, lane, src, tick, seen, value in arrivals:
            if not self.before <= seen < cutoff or tick > seen:
                raise ValueError("packet not available at this cut")
            self.history[stream][lane].append((src, tick, seen, value))
            changed.add((stream, lane))
        for stream, lane in changed:
            records = self.history[stream][lane]
            records.sort(key=lambda r: (r[2], r[1], r[0]))
            fired = checks(*self.rules[lane], tuple(records))
            for j, yes in enumerate(fired):
                if yes:
                    self.held[stream][j] |= 1 << lane
        self.before = cutoff
        return [row[:] for row in self.held]


def serve():
    agent = None
    for line in sys.stdin:
        msg = json.loads(line)
        if "fit" in msg:
            result = fit(msg["fit"])
        elif "start" in msg:
            agent = Observer(msg["start"], msg["count"])
            result = list(METHODS)
        else:
            # Request identity is not needed even in the second phase.
            result = agent.receive(msg["cut"], msg["arrivals"])
        print(json.dumps(result, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    serve()
