"""Record local-clock decisions first. Reveal this round's work only afterwards."""

from contextlib import contextmanager
from csv import writer
from hashlib import sha256
from io import StringIO
from itertools import product
import json
import subprocess
import sys

import plant
from reader import SYMBOLS, choices


def tab(columns, records):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    head = columns.split()
    out.writerow(head)
    for row in records:
        assert len(head) == len(row)
        out.writerow(row)
    return buf.getvalue()


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def pretty(obj):
    return json.dumps(obj, sort_keys=True, indent=2)+"\n"


class Record:
    def __init__(self):
        self.previous = bytes(32)
        self.rows = []

    def put(self, t, kind, body):
        raw = pack([t, kind, body]).encode("ascii")
        self.previous = sha256(self.previous+raw).digest()
        self.rows.append((t, kind, len(raw), self.previous.hex()))


@contextmanager
def recipient(count):
    with subprocess.Popen([sys.executable, "-I", "-S", "-B", "reader.py"],
                          text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def ask(packet):
            child.stdin.write(pack(packet)+"\n")
            child.stdin.flush()
            line = child.stdout.readline()
            if not line:
                raise ValueError("no observation receipt")
            return json.loads(line)
        try:
            if ask({"open": count}) != count:
                raise ValueError("wrong experiment size")
            yield ask
        finally:
            child.stdin.close()
            if child.wait() != 0:
                raise ValueError("observer failed")


def send_later(due, t, values, details):
    for slot, (world, offset, profile) in enumerate(details):
        for col, bit in enumerate(values[world]):
            delay = plant.delay(profile, col, t)
            if delay is None or not 1 <= t+delay <= 23:
                continue
            tag = 100+t+plant.OFFSETS[offset][col]
            due[t+delay][slot].append((col, tag, bit))


def aligned(past, new):
    """Known global time benchmark. Rows are still subject to the true cut."""
    for col, t, bit in new:
        past[col][bit] |= 1 << (t+5)
    return choices(*(tuple(item) for item in past))


def retroactive(work, world, profile):
    """Illegal comparator run only after the last reveal."""
    past = [[0, 0, 2] for _ in range(4)]
    series = []
    for r in plant.TIMES:
        new = []
        for t in (range(-2, 1) if r == 1 else (r-1,)):
            values = work[world][t-1] if t > 0 else (0, 0, 0, 0)
            for col, bit in enumerate(values):
                lag = plant.delay(profile, col, t)
                if lag is not None and t+lag >= 1:
                    new.append((col, t, bit))
        series.append(SYMBOLS[aligned(past, new)])
    return "".join(series)


def bits(mask):
    return "".join(str((mask >> j) & 1) for j in range(24))


def run(stage, kind):
    label = f"{stage}_{kind}"
    table = plant.old_table(kind)
    history = Record()
    worlds = list(product(plant.LOADS, plant.LOADS, plant.GATES))
    details = list(product(range(len(worlds)), range(3), plant.PROFILES))
    count = len(details)
    assert count == 8064
    history.put(0, "freeze", [table, count])
    views = [[""]*6 for _ in details]
    due = [[[] for _ in details] for _ in range(24)]
    for t in (-2, -1, 0):
        send_later(due, t, [(0, 0, 0, 0)]*len(worlds), details)
    known = [[[0, 0, 2] for _ in range(4)] for _ in details]
    work = [[] for _ in worlds]
    trials = plant.live(stage, kind)
    original = []
    with recipient(count) as ask:
        for r in plant.TIMES:
            packet = {"before": r, "batches": due[r-1]}
            decisions = ask(packet)
            true_clock = []
            for slot, (world, offset, profile) in enumerate(details):
                new = [(col, local-100-plant.OFFSETS[offset][col], value)
                       for col, local, value in due[r-1][slot]]
                mask = aligned(known[slot], new)
                true_clock.append(mask)
                local, naive, clocks, last, most = decisions[slot]
                coded = "".join(str((clocks >> (3*i)) & 7) for i in range(4))
                for j, symbol in enumerate((SYMBOLS[local], SYMBOLS[naive], coded,
                                             str(last), str(most), SYMBOLS[mask])):
                    views[slot][j] += symbol
            history.put(r, "before", [packet, decisions, true_clock])
            # No next() on the apparatus before the independent record above.
            frame = next(trials)
            original.append(frame)
            y = []
            for w, (left, right, gate) in enumerate(worlds):
                inputs = frame[left, right]
                item = (*inputs[:3], plant.output(gate, *inputs))
                y.append(item)
                work[w].append(item)
            history.put(r, "reveal", [r % 4, y])
            send_later(due, r, y, details)
            due[r-1] = None

    ground = []
    for w, (left, right, gate) in enumerate(worlds):
        trace = [frame[left, right] for frame in original]
        effect = plant.interventions(gate, trace)
        columns = ["".join(map(str, col)) for col in zip(*work[w], strict=True)]
        first_split = next((r for r, (a, b, _, _) in enumerate(work[w], 1) if a != b), 0)
        first_error = next((r for r, (_, _, m, y) in enumerate(work[w], 1)
                            if table[1][m] is not None and table[1][m] != y), 0)
        ground.append((w, left, right, gate, *columns, *map(bits, effect), first_split, first_error))

    offline = {}
    marks = []
    for slot, (world, offset, profile) in enumerate(details):
        key = world, profile
        if key not in offline:
            offline[key] = retroactive(work, world, profile)
        marks.append((slot, world, offset, profile, *views[slot], offline[key]))
    return {
        label+"_work.csv": tab("world left right gate A B M Y effectA effectB F U", ground),
        label+"_marks.csv": tab("slot world offset profile local literal clocks last most known "
                                "backfill", marks),
        label+"_log.csv": tab("round phase bytes digest", history.rows),
    }, table


def outputs(stage):
    import score
    records, fitted = {}, {}
    for machine in ("queue", "cool"):
        files, old = run(stage, machine)
        fitted[machine] = old
        records.update(files)
    records[stage+"_old.json"] = pretty(fitted)
    records.update(score.outputs(stage, records))
    return records
