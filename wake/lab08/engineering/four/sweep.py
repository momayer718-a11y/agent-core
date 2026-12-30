"""Third calendar. Conserve the visible carts, vary hidden capacity."""

from itertools import product
import json
from subprocess import Popen, PIPE
import sys

from freeze import calibration
from guard import record
from learning import Note
from motors import mixed
from plant import Case, Mill, START, CAPACITY, WORLDS, REPORTS, seen
from run_grid import ROOT, checked, send, sight, table, encode, trace, STATS, SCORES

END = 119
PAUSES = {"run": None}
PAUSES.update({"s" + str(t): t for t in range(68, 80) if t % 4 != 2})
OUTLETS = ("direct", "bypass", "reserve")


def third_grid():
    for world, lengths in WORLDS.items():
        for d, w, drive, neighbor, name, outlet, delivery in product(
                lengths, (0, 20, 21, 22, 23), PAUSES, ("early", "sync", "late"),
                "ab", OUTLETS, REPORTS):
            yield Case(world, d, 72, w, int(w != 0), drive, neighbor, name, outlet, delivery)


def demand(c, t):
    busy = c.rush and c.gap + c.wait <= t < c.gap + c.wait + 8
    shift = {"early": -4, "sync": 0, "late": 4}[c.neighbor]
    regular = t % 4 == 0
    q = busy or (regular and t != c.gap)
    side = busy or (regular and t != c.gap + shift)
    stroke = t % 4 != 2 and t != PAUSES[c.drive]
    return int(q), int(side), int(stroke)


class Plant(Mill):
    def __init__(self, case):
        super().__init__(case, demand)
        self.positions = [0] * 4

    def tick(self, t, stop="-"):
        row = super().tick(t, stop)
        if self.case.link != "reserve":
            return row
        q, _, u, a, b = row
        # This outlet has four dedicated carts. Neither visible line supplies it.
        index = self.positions.index(0) if q and 0 in self.positions else None
        step = u if self.case.world == "lift" else 1
        self.positions = [max(0, p - step) for p in self.positions]
        if index is not None:
            self.positions[index] = self.case.distance
        return q, int(index is not None), u, a, b


def prepare(c):
    plant = Plant(c)
    for t in range(-START, 0):
        plant.tick(t)
    return plant, [plant.tick(t) for t in range(START)]


def probes(c):
    tests = [prepare(c)[0].tick(START, action)[1] for action in ("-", "a", "b")]
    changed = "".join(k for k, y in zip("ab", tests[1:]) if y != tests[0])
    return "".join(map(str, tests)), changed or "-"


def seal():
    school, _ = calibration(mixed)
    first = record(school.note(school.initial), 0)
    checked(first == "1.63.63.63.63.0.-----|0|000-", "old recommendation")
    # Both names possible, both full. Removing each of them has a distinct effect.
    note = Note(1, 4, 2, 4, 2, 6, "-B---")
    checked(record(note, 0).endswith("|011-"), "agreement")
    checked(record(note, 2).endswith("|011a"), "one survivor")
    checked(record(note, 6).endswith("|010-"), "vacuous agreement")
    return first


def conduct(cases):
    old = None
    mills = []
    data, logs = [[] for _ in cases], [[] for _ in cases]
    for c in cases:
        plant, prior = prepare(c)
        if old is None:
            old = prior
        checked(prior == old, "old records differ")
        mills.append(plant)
    arrivals = {r: sight(r, END) for r in REPORTS}
    cmd = [sys.executable, "-I", "-B", "-S", str(ROOT / "guard.py")]
    with Popen(cmd, text=True, stdin=PIPE, stdout=PIPE) as watcher:
        try:
            book = send(watcher, [old, CAPACITY])
            checked(book["initial"] == seal(), "initial advice")
            for path in logs:
                path.append(book["initial"])
            state = [0] * len(cases)
            for t in range(START, END + 1):
                packet = []
                for c, mill, past, key, path in zip(cases, mills, data, state, logs):
                    checked(len(path) == t - START + 1, "prior warning missing")
                    row = mill.tick(t)
                    past.append(row)
                    frame = row[1:3]
                    e = arrivals[c.report].get(t)
                    if e is not None:
                        frame += (e,) + past[e - START][3:]
                    packet.append((key, frame))
                codes = {pair: i for i, pair in enumerate(sorted(set(packet)))}
                result = send(watcher, list(codes))
                checked(len(result) == len(codes), "missing warning")
                state = [codes[p] for p in packet]
                for path, index in zip(logs, state):
                    path.append(result[index])
            checked(send(watcher, []) == "finished", "open ledger")
            watcher.stdin.close()
            checked(not watcher.stdout.read() and watcher.wait() == 0, "observer output")
        finally:
            if watcher.poll() is None:
                watcher.kill()
    book.update(old=encode(old), slots=CAPACITY, last=END)
    return book, data, logs, [probes(c) for c in cases]


def decode(code):
    note, burned, marks = code.split("|")
    return Note.unpack(note), int(burned), marks


def build():
    cases = list(third_grid())
    checked(len(cases) == len(set(cases)) == 10800, "third denominator")
    book, data, logs, labels = conduct(cases)
    notes, tapes, flows, cache = {}, {}, {}, {}
    result, scores = [], []
    for i, (c, past, log, label) in enumerate(zip(cases, data, logs, labels)):
        flow = encode(past)
        path = "/".join(str(notes.setdefault(s, len(notes))) for s in log)
        key = tapes.setdefault(path, len(tapes))
        if key not in cache:
            cache[key] = [decode(v)[0] for v in log]
        stats, audit = trace(c, past, cache[key], label[1], END, book["rules"])
        result.append((i, *c, *label, flows.setdefault(flow, len(flows)), key, *stats))
        scores.extend((i, *row) for row in audit)
    return {
        "sweep_book.json": json.dumps(book, indent=2, sort_keys=True) + "\n",
        "sweep_cases.csv": table(["id", *Case._fields, "test", "effect", "flow",
                                  "tape", *STATS], result),
        "sweep_scores.csv": table(["id", *SCORES], scores),
        "sweep_flows.csv": table(["flow", "request_output_stroke_a_b"], enumerate(flows)),
        "sweep_notes.csv": table(["note", "record"], enumerate(notes)),
        "sweep_tapes.csv": table(["tape", "notes"], enumerate(tapes)),
        "sweep_arrival.csv": table(
            ["report", "occur", "seen", "state"],
            ((r, t, e if e is not None else "",
              "missing" if e is None else "late" if e > END else "received")
             for r in REPORTS for t in range(START, END + 1) for e in [seen(r, t)])),
    }


if __name__ == "__main__":
    print(seal())
