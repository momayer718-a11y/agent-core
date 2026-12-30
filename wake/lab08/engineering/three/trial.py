"""Two-process protocol. The rig cannot release a product before acknowledgement."""

from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple

from ledger import stamp
from rig import MODES, QUERIES, Rig, csv_text


ROOT = Path(__file__).resolve().parent
NAMES = ("single", "diff", "reply")


class Trace(NamedTuple):
    order: str
    site: str
    cut: int
    mode: str
    closed: tuple
    openings: tuple
    proposed: str
    outcomes: str
    masks: tuple

    def pack(self):
        changes = [str(t + 1) + s for t, s in enumerate(self.openings) if s != self.closed[t]]
        return [self.order, self.site, self.cut, self.mode, "/".join(self.closed),
                "/".join(changes) or "-", self.proposed, self.outcomes, *self.masks]


def unpack(spec, events, width):
    """Losslessly remove duplicate opening readings from the exported ledger."""
    order, site, cut, mode = spec
    if len(events) != 1 + 2 * len(order) or "".join(s[0] for s in events[1::2]) != order:
        raise ArithmeticError("journal does not match request order")
    closed = (events[0][:7], *(s[1:8] for s in events[2::2]))
    opens = tuple(s[1:8] for s in events[1::2])
    answers = "".join(s[8] for s in events[1::2])
    returned = "".join(s[0] for s in events[2::2])
    flags = tuple("".join(s[i] for s in events) for i in range(-width, 0))
    return Trace(order, site, cut, mode, closed, opens, answers, returned, flags)


def exchange(proc, obj):
    proc.stdin.write(json.dumps(obj, separators=(",", ":")) + "\n")
    proc.stdin.flush()
    response = proc.stdout.readline().rstrip("\n")
    if not response:
        raise RuntimeError("independent journal did not respond")
    return response


def run_batch(program, rule, specs, rigs, width):
    if not specs or len(specs) != len(rigs) or len({len(s[0]) for s in specs}) != 1:
        raise ValueError("expected parallel schedules of equal length")
    stamps = []
    args = [sys.executable, "-I", "-B", "-S", str(ROOT / program)]
    with subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        proc.stdin.write(json.dumps(rule) + "\n")
        stamps.append(exchange(proc, ["start", [m.snapshot() for m in rigs]]))
        for t in range(len(specs[0][0])):
            # No subsequent request is supplied to the reader at this point.
            queries = [s[0][t] for s in specs]
            requests = [q + m.open(QUERIES.index(q)) for q, m in zip(queries, rigs)]
            stamps.append(exchange(proc, ["ask", requests]))
            # Both old answers and all holds have been recorded in the child.
            delivered = ["".join(m.release(QUERIES.index(q))) for q, m in zip(queries, rigs)]
            stamps.append(exchange(proc, ["see", delivered]))
        events = json.loads(exchange(proc, ["finish", []]))
        proc.stdin.close()
        if proc.wait() or list(map(stamp, events)) != stamps:
            raise ArithmeticError("journal differs from live acknowledgements")
    traces = [unpack(spec, log, width)
              for spec, log in zip(specs, zip(*events, strict=True), strict=True)]
    return traces, stamps


def schedules(length, cuts, mode):
    return [("".join(word), site, cut, mode)
            for word in product(QUERIES, repeat=length) for site in QUERIES for cut in cuts]


def records(rules, program="watcher.py", names=NAMES, length=6, cuts=(2, 4),
            modes=MODES, factory=None):
    rows = {}
    receipts = [["world", "mode", "index", "phase", "batch", "check"]]
    for world, rule in sorted(rules.items()):
        rows[world] = []
        for mode in modes:
            specs = schedules(length, cuts, mode)
            if factory is None:
                machines = [Rig(world, site=QUERIES.index(site), cut=cut, mode=mode)
                            for _, site, cut, _ in specs]
            else:
                machines = [factory(world, spec) for spec in specs]
            traces, stamps = run_batch(program, rule, specs, machines, len(names))
            rows[world].extend(traces)
            for index, mark in enumerate(stamps):
                phase = "start" if not index else "ask" if index % 2 else "see"
                receipts.append([world, mode, index, phase, len(traces), mark])
    return rows, csv_text(receipts)


def ledger_text(traces, names=NAMES):
    fields = ["order", "site", "cut", "mode", "closed", "changed_at_door",
              "old_answer", "returned", *names]
    return csv_text([fields, *(t.pack() for t in traces)])
