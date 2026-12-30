"""Independent ledger checks. No imports from either worker or the experiment."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path
import csv
import json

HERE = Path(__file__).resolve().parent
BASE = ("now", "keep", "habit", "natural", "stop")
SUFFIXES = ("", "hide", "swap", "hidecue", "swapcue")


def require(test, detail):
    if not test:
        raise ValueError(detail)


def rows(name):
    with (HERE / name).open() as file:
        yield from csv.DictReader(file)


def words():
    return [format(i, "06b") for i in range(64)]


def arms(development):
    return BASE + tuple(s+t for s in ("A" if development else "AB") for t in SUFFIXES)


def find(values):
    return min((i for i, v in enumerate(values, 1) if v), default=0)


def changed(x, y):
    return find(a != b for a, b in zip(x, y, strict=True))


def dates(p, prior, shift, early):
    # Independently expand the two release calendars in focal order.
    grid = list(range(8, 8+11*p, p))
    first = grid.copy()
    first[2] -= prior
    for i, value in enumerate(early, 5):
        first[i] -= int(value)
    second = [4]+grid[1:5]+[x+shift for x in grid[5:]]
    return first, second


def contact(a, b, heat):
    # The first starter leaves a set of warm ticks for the second.
    if a == b:
        return 9, 6
    warm = range(min(a, b)+1, min(a, b)+1+heat)
    return 4-int(a in warm), 4-int(b in warm)


def next_action(t, costs, prior_actions, arm):
    i = len(costs)
    if arm == "now" or i < 2:
        return 0
    if arm == "stop":
        return 3 if i < 5 else 0
    if not prior_actions[-1]:
        return 3 if costs[-1] is not None and costs[-1]-costs[0] > 3 else 0
    if arm in ("keep", "habit", "natural") or 3 not in prior_actions[:-1]:
        return 3
    if costs[-1] is None or costs[-1] >= costs[0]:
        return 3
    def early(k):
        # Compare elapsed time to an integral number of first intervals.
        return (t[1]-t[0])*k - (t[k]-t[0])
    if arm.startswith("A"):
        return 0 if early(i-1) == 1 else 3
    if arm.startswith("B"):
        found = any(prior_actions[k] and costs[k] == costs[0] and early(k) == early(i-1)
                    for k in range(i-1))
        return 0 if found else 3
    raise ValueError(arm)


def raw(p, u, h, b, word, arm, target):
    times = dates(p, u, b, word)
    acts, costs, observed, elapsed = ([[], []] for _ in range(4))
    record = [[], []]
    for i in range(11):
        start = []
        for d in (0, 1):
            w = next_action(times[d], observed[d], acts[d], arm) if arm != "stop" or d == 0 else 0
            acts[d].append(w)
            start.append(times[d][i]+w)
        physical = contact(*start, h)
        for d in (0, 1):
            service = physical[d]
            end = start[d]+service
            record[d].append([times[d][i], acts[d][-1], start[d], end, end])
            elapsed[d].append(end-times[d][i])
            costs[d].append(service)
            if d == 0 and i+1 == target:
                service = None if "hide" in arm else contact(start[0], start[1]+(1 if b == 0 else -1), h)[0]
            observed[d].append(service)
        require(i == 10 or max(r[-1][3] for r in record) < min(t[i+1] for t in times), "pending pair")
    require(not any(acts[1]), "unexpected partner pause")
    return dict(w=acts, cost=costs, shown=observed, elapsed=elapsed, rows=record)


def render(series):
    return "".join(str(t) if t is not None else "-" for t in series)


def score(now, ref):
    a, b = now["elapsed"], ref["elapsed"]
    diffs = [[x-y for x, y in zip(old, new)] for old, new in zip(b, a)]
    flat = diffs[0]+diffs[1]
    changes = {}
    for d in range(2):
        changes["save"+str(d)] = sum(diffs[d])
        changes["peak"+str(d)] = max(a[d])-max(b[d])
        changes["late"+str(d)] = sum(x <= 7 for x in b[d])-sum(y <= 7 for y in a[d])
    weak = max(changes[k] for k in ("peak0", "peak1", "late0", "late1")) <= 0
    minimum = min(changes["save0"], changes["save1"])
    changes.update(lost=-sum(x for x in flat if x < 0), saved=sum(x for x in flat if x > 0),
                   clean=int(min(flat) >= 0), joint=int(weak and minimum > 0),
                   harm=int(not weak or minimum < 0),
                   effect=find(any(v) for v in zip(*diffs)), gain=find(max(v) > 0 for v in zip(*diffs)))
    return changes


@lru_cache(maxsize=4)
def expected(p, u, h, word, development):
    def replay(arm, target=0):
        return [raw(p, u, h, b, word, arm, target) for b in (0, 1)]
    keep, direct = replay("keep"), replay("now")
    flat = [raw(p, u, h, b, "000000", "keep", 0) for b in (0, 1)]
    old = changed(keep[0]["cost"][0], keep[1]["cost"][0])
    early = word.find("1")+6 if "1" in word else 0
    results = {}
    for name in arms(development):
        target = (old if name.endswith("cue") else early) if name not in BASE and len(name) > 1 else 0
        if name in ("keep", "habit", "natural"):
            runs = keep
        elif name == "now":
            runs = direct
        else:
            runs = replay(name, target)
        compare = direct if name == "habit" else flat if name == "natural" else keep
        clue = changed(runs[0]["shown"][0], runs[1]["shown"][0])
        split = changed(runs[0]["w"][0], runs[1]["w"][0])
        for b, s in enumerate(runs):
            x = s["w"][0]
            stop = min((j for j in range(6, 12) if x[2] == 3 and x[j-1] == 0), default=0)
            back = min((j for j in range(stop+1, 12) if stop and x[j-1] == 3), default=0)
            info = dict(edit=target, x=render(x), y=render(s["w"][1]), bill=render(s["cost"][0]),
                        peer=render(s["cost"][1]), read=render(s["shown"][0]), old=old, clue=clue,
                        seen=clue+1 if 1 <= clue <= 10 else 0, split=split, stop=stop, back=back)
            info.update(score(s, compare[b]))
            results[b, name] = info
    return results


def add(count, point, word, b):
    count["runs"] += 1
    count["early"] += "1" in word
    for key, ref in (("old_change", "old"), ("visible", "seen"), ("split", "split"),
                     ("stops", "stop"), ("back", "back"), ("gain", "gain")):
        count[key] += int(point[ref] > 0)
    count["last_change"] += int(point["old"] == 11)
    count["wrong"] += int(b == 0 and point["stop"] > 0)
    count["missed"] += int(b == 1 and point["stop"] == 0)
    count["clean_joint"] += point["joint"] * point["clean"]
    for k in "joint harm clean save0 save1 peak0 peak1 late0 late1 lost saved".split():
        count[k] += point[k]


def verify_ledgers(development):
    if development:
        periods, priors, heats = (16,), (0,), (0, 1)
        logs, summary = ["dev.csv"], "dev_totals.csv"
    else:
        periods, priors, heats = (13, 19), (0, 1), (0, 1, 2)
        logs, summary = ["held13.csv", "held19.csv"], "totals.csv"
    calendars = [s for s in words() if not development or s.count("1") <= 1]
    todo = set(product(periods, priors, heats, range(2), range(2), calendars, arms(development)))
    n = len(todo)
    totals = defaultdict(Counter)
    for filename in logs:
        for line in rows(filename):
            p, u, h, b, f = [int(line.pop(k)) for k in "period prior heat shift focus".split()]
            w, arm = line.pop("early"), line.pop("arm")
            todo.remove((p, u, h, b, f, w, arm))
            require(development or filename == f"held{p}.csv", "period allocation")
            oracle = expected(p, u, h, w, development)[b, arm]
            require({k: str(v) for k, v in oracle.items()} == line, ("trial", p, u, h, b, f, w, arm))
            add(totals[p, u, h, b, arm], oracle, w, b)
    require(not todo and n == (560 if development else 46080), "incomplete ledger")
    for line in rows(summary):
        p, u, h, b = [int(line.pop(k)) for k in "period prior heat shift".split()]
        arm = line.pop("arm")
        require(dict(totals.pop((p, u, h, b, arm))) == {k: int(v) for k, v in line.items()},
                ("summary", arm))
    require(not totals, "missing totals")
    if development:
        examples = {}
        for h, b in product((0, 1), repeat=2):
            a, alt = [raw(16, 0, h, d, "010000", "A", 0) for d in (b, 1-b)]
            examples[str(h)+str(b)] = dict(rows=a["rows"], seen=a["shown"], other=alt["rows"])
        require(examples == json.loads((HERE/"example.json").read_text()), "example traces")
    return n


def twin_checks():
    blob = json.loads((HERE/"twins.json").read_text())
    for row in blob:
        p, u, h, b, d, word = row["calendar"]
        require(p == 13 and not d and word == "010000", "example calendar")
        acts = raw(p, u, h, b, word, "keep", 0)["rows"]
        require(row["focal"] == acts[0] and row["other"] == acts[1], "paired history")
        for action in (0, 3):
            a, peer = contact(action, b, h)
            require(row["normal"][str(action)] == [a+action, peer], "normal next job")
    require([(r["calendar"][1], r["calendar"][2], r["calendar"][3]) for r in blob] ==
            list(product((0, 1), range(3), range(2))), "paired cases")
    for i, j in ((1, 2), (3, 4)):
        require(blob[i]["focal"] == blob[j]["focal"], "expected matching focal records")
    require(blob[9]["focal"] != blob[10]["focal"], "missing reference difference")


if __name__ == "__main__":
    print("Checked development rows", verify_ledgers(True))
    print("Checked held rows", verify_ledgers(False))
    twin_checks()
    print("Reference histories and continuations agree.")
