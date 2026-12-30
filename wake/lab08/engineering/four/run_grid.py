"""Run the plant and a separate reader in lockstep. Return in-memory tables."""

import csv
from io import StringIO
import json
from pathlib import Path
from subprocess import Popen, PIPE
import sys

from learning import Note, POLICIES
from plant import CAPACITY, START, Case, clockwork, first_grid, impact, seen, warm

ROOT = Path(__file__).resolve().parent


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def table(columns, rows):
    buf = StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(columns)
    out.writerows(rows)
    return buf.getvalue()


def send(process, payload):
    process.stdin.write(json.dumps(payload, separators=(",", ":")) + "\n")
    process.stdin.flush()
    line = process.stdout.readline()
    checked(line, "observer exited before recording a decision")
    return json.loads(line)


def sight(report, end):
    out = {}
    for t in range(START, end + 1):
        s = seen(report, t)
        if s is not None and s <= end:
            checked(s not in out and s >= t, "bad delivery")
            out[s] = t
    return out


def conduct(cases, calendar, end, script):
    actual = [[] for _ in cases]
    states, manual = [], None
    for c in cases:
        mill, old = warm(c, calendar)
        states.append(mill)
        if manual is None:
            manual = old
        checked(old == manual, "old histories differ")
    available = {c.report: sight(c.report, end) for c in set_by_report(cases)}
    command = [sys.executable, "-I", "-B", "-S", str(ROOT / script)]
    with Popen(command, text=True, stdin=PIPE, stdout=PIPE) as process:
        try:
            book = send(process, [manual, CAPACITY])
            logs = [[book["initial"]] for _ in cases]
            indices = [0] * len(cases)
            for t in range(START, end + 1):
                # No request at t is processed until all records for t-1 are in.
                packets = []
                for c, past, mill, prev, log in zip(cases, actual, states, indices, logs):
                    checked(len(log) == t - START + 1, "missing prior decision")
                    row = mill.tick(t)
                    past.append(row)
                    packet = row[1:3]
                    e = available[c.report].get(t)
                    if e is not None:
                        packet += (e,) + past[e - START][3:]
                    packets.append((prev, packet))
                # Sorting identical prefixes hides row names and multiplicity.
                ids = {prefix: i for i, prefix in enumerate(sorted(set(packets)))}
                answers = send(process, list(ids))
                checked(len(answers) == len(ids), "unanswered batch")
                indices = [ids[pair] for pair in packets]
                for log, i in zip(logs, indices):
                    log.append(answers[i])
            checked(send(process, []) == "finished", "incomplete observer run")
            process.stdin.close()
            checked(process.stdout.read() == "" and process.wait() == 0, "extra output")
        finally:
            if process.poll() is None:
                process.kill()
    # Interventions only after the process has closed.
    labels = [impact(c, calendar) for c in cases]
    return manual, book, actual, logs, labels


def set_by_report(cases):
    return {c.report: c for c in cases}.values()


def first(values):
    return next(iter(values), "")


def trace(c, rows, seq, truth, end, rules):
    fail = first(t for t, row in enumerate(rows, START)
                 if row[0] and row[1] != seq[t - START].reply)
    cutoff = fail - 1 if fail else end
    differences = [t for t, row in enumerate(rows, START) if row[3] != row[4]]
    visible = [seen(c.report, t) for t in differences]
    visible = [v for v in visible if v is not None and v <= end]
    missing = sum(seen(c.report, t) is None for t in range(START, end + 1))
    pending = sum((seen(c.report, t) or 0) > end for t in range(START, end + 1))
    pivot = seq[cutoff - START + 1]
    one = pivot.a | pivot.b
    if not one:
        kind = "empty"
    elif pivot.a and pivot.b:
        kind = "both"
    else:
        kind = "one" if one.bit_count() == 1 else "several"
    law = rules[one.bit_length() - 1] if kind == "one" else "-"
    target = ("t" if c.world == "belt" else "m") + str(c.distance)
    identified = int(truth != "-" and pivot.calls[0].lower() == truth and law == target)
    hits = sum(row[0] and row[1] for row in rows)
    misses = sum(row[0] and not row[1] for row in rows)
    stats = (fail, cutoff, first(differences), first(visible), missing, pending,
             hits, misses, pivot.pack(), kind, law, identified)
    audit = []
    for j, policy in enumerate(POLICIES):
        calls = [note.calls[j] for note in seq]
        named = [(t, k.lower()) for t, k in enumerate(calls, START - 1) if k != "-"]
        before = calls[cutoff - START + 1]
        key = before.lower()
        correct = int(key != "-" and key == truth)
        wrong = int(key != "-" and key != truth)
        stable = ""
        if correct and fail:
            t = cutoff
            while t > START - 1 and calls[t - START].lower() == truth:
                t -= 1
            stable = fail - t
        first_call = first(t for t, k in named)
        first_bad = first(t for t, k in named if k != truth)
        first_good = first(t for t, k in named if k == truth)
        flip = first(t for t, k in named if k != named[0][1])
        lost = first(t for t, k in enumerate(calls, START - 1)
                     if first_call != "" and t > first_call and k == "-")
        held = [y for (q, y, *_), k in zip(rows, calls) if q and k.isupper()]
        caught = held.count(0)
        wasted = held.count(1)
        audit.append((policy, before, correct, wrong, int(key == "-"),
                      int(key != "-" and truth == "a"), first_call, first_good,
                      first_bad, flip, lost, stable, int(bool(fail) and before.isupper()),
                      caught, wasted, misses - caught, hits - wasted))
    return stats, audit


STATS = ("T cutoff diff visible missing pending served denied pivot "
         "kind law identified").split()
SCORES = ("policy call right wrong abstain fixed_right first first_right first_wrong "
          "switch retract lead at_T catch waste miss keep").split()


def encode(rows):
    return "/".join("".join(map(str, r)) for r in rows)


def build(prefix="dev", grid=first_grid, calendar=clockwork, end=95, script="observer.py"):
    cases = list(grid())
    checked(len(cases) == len(set(cases)), "duplicate cases")
    manual, book, actual, logs, labels = conduct(cases, calendar, end, script)
    out = {}
    book.update(old=encode(manual), slots=CAPACITY, last=end)
    out["book.json"] = json.dumps(book, indent=2, sort_keys=True) + "\n"
    circuits, notes, tapes, decoded = {}, {}, {}, {}
    rows, scores = [], []
    for i, (c, data, log, label) in enumerate(zip(cases, actual, logs, labels)):
        wire = encode(data)
        path = "/".join(str(notes.setdefault(x, len(notes))) for x in log)
        track = tapes.setdefault(path, len(tapes))
        if track not in decoded:
            decoded[track] = [Note.unpack(x) for x in log]
        stats, audit = trace(c, data, decoded[track], label[1], end, book["rules"])
        rows.append((i, *c, *label, circuits.setdefault(wire, len(circuits)), track, *stats))
        scores.extend((i, *row) for row in audit)
    out["cases.csv"] = table(["id", *Case._fields, "test", "effect", "flow", "tape",
                              *STATS], rows)
    out["scores.csv"] = table(["id", *SCORES], scores)
    out["flows.csv"] = table(["flow", "request_output_stroke_a_b"], enumerate(circuits))
    out["notes.csv"] = table(["note", "record"], enumerate(notes))
    out["tapes.csv"] = table(["tape", "notes"], enumerate(tapes))
    out["arrival.csv"] = table(
        ["report", "occur", "seen", "state"],
        ((c.report, t, s if s is not None else "",
          "missing" if s is None else "late" if s > end else "received")
         for c in set_by_report(cases) for t in range(START, end + 1)
         for s in [seen(c.report, t)]))
    return {prefix + "_" + k: v for k, v in out.items()}


if __name__ == "__main__":
    for filename, contents in build().items():
        print(filename, len(contents.splitlines()), len(contents.encode()))
