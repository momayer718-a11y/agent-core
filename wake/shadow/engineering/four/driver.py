"""Observe a close only after recording the answer at the previous boundary."""

from collections import defaultdict
from itertools import product
from pathlib import Path
import csv
import io
import json
import subprocess
import sys

from machine import NAMES, charges, csv_text, delivery, digits, impact, lines, old_runs
from observer import fit

HERE = Path(__file__).resolve().parent


def freeze():
    records = list(old_runs())
    pooled = defaultdict(list)
    for device, *row in records:
        pooled[device].append(row)
    rules = {k: fit(v) for k, v in pooled.items()}
    return {"old.csv": csv_text("device work charges labels", records),
            "rule.json": json.dumps(rules, sort_keys=True, indent=2) + "\n"}


def old_rules():
    return json.loads((HERE / "rule.json").read_text())


def event(view, k, tape):
    """k batches completed. Slice indices [first,stop) identify event batches."""
    if view == "nominal":
        return None
    if view == "each":
        return [k-1, k, int(tape[k-1])]
    if view == "delay":
        return [k-2, k-1, int(tape[k-2])] if k > 1 else None
    if view == "odd":
        return [k-1, k, int(tape[k-1])] if k % 2 else None
    if view == "two":
        return [k-2, k, int(tape[k-2])+int(tape[k-1])] if k % 2 == 0 else None
    raise ValueError(view)


def first_difference(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b, strict=True), 1) if x != y), 0)


def physical(device, stream, route, renamed, sync):
    left, right = lines(stream, sync)
    a, b = (digits(charges(device, side)) for side in (left, right))
    architecture = "sync" if sync else "single"
    chosen = delivery(stream, route, architecture)
    rates = digits(charges(device, w)[0] for w in chosen)
    if rates != digits(charges(device, w)[0] for w in (left, right)[1-route]):
        raise ValueError("nominal reversal test failed")
    # The two words are sorted by the visible aliases, not by delivery order.
    names = NAMES[renamed]
    slots = tuple(s for _, s in sorted(zip(names, (left, right))))
    return dict(device=device, work=stream, route=route, renamed=renamed, sync=int(sync),
                line0=a, line1=b, nominal=rates, billed=(a, b)[route],
                impact=impact(device, stream, route, architecture),
                word_split=first_difference(left, right), bill_split=first_difference(a, b),
                slots=slots)


def observe(rule, records, view, folder):
    n = len(records[0]["work"])
    with subprocess.Popen([sys.executable, "-B", "-I", "-S", "observer.py"], cwd=folder,
                          text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as actor:
        def step(batch):
            print(json.dumps(batch, separators=(",", ":")), file=actor.stdin, flush=True)
            answer = actor.stdout.readline().strip()
            if len(answer) != len(records) or set(answer) - set("ab?x"):
                raise ValueError("incomplete judgment")
            return answer

        transcript = [step({"rule": rule, "streams": len(records)})]
        for k in range(1, n+1):
            batch = [[a[k-1]+b[k-1], int(row["nominal"][k-1]), event(view, k, row["billed"])]
                     for row in records for a, b in [row["slots"]]]
            transcript.append(step(batch))
        actor.stdin.close()
        if actor.wait() != 0:
            raise ValueError("reader exited")
    return ["".join(path) for path in zip(*transcript, strict=True)]


def collect(device, streams, rules, views, sync=False, folder=HERE):
    records = [physical(device, s, route, flip, sync)
               for s, route, flip in product(streams, range(2), range(2))]
    for view in views:
        for row in records:
            row["seen_"+view] = next((k for k in range(1, len(row["work"])+1)
                                      if event(view, k, row["line0"]) != event(view, k, row["line1"])), 0)
        for name, rule in rules.items():
            paths = observe(rule, records, view, folder)
            for row, path in zip(records, paths, strict=True):
                row[name+"_"+view] = path
    for row in records:
        del row["slots"]
    return records


def serialize(rows):
    fields = list(rows[0])
    return csv_text(" ".join(fields), ([row[k] for k in fields] for row in rows))


def decode(text):
    for row in csv.DictReader(io.StringIO(text)):
        for key in row:
            if key in ("route", "renamed", "sync", "word_split", "bill_split") or key.startswith("seen_"):
                row[key] = int(row[key])
        yield row
