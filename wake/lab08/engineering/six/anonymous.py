"""Replay anonymous observations by depth, withholding history of submissions."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from review import check, events, read_table, write


FAMILIES = [
    ("one", ("dev", "hold"), "immediate keep exact pooled finish older"),
    ("two", ("short", "phase"), "immediate keep exact bridge carry bounce tail older"),
    ("three", ("board", "test"), "immediate keep bounce floor fixed loose older finish"),
]


def plan(data, tag, names):
    dates, paths = events(data, tag)
    clock = {(r["id"], r["arm"]): int(r["calendar"]) for r in read_table(data, tag, "cases")}
    tracks = {name: Counter() for name in names}
    for r in read_table(data, tag, "runs"):
        key = r["rule"]
        if key in tracks:
            t = clock[r["id"], r["arm"]]
            tracks[key][t, int(r["trace"])] += 1
    for key, pairs in tracks.items():
        levels = []
        for (t, trace), count in pairs.items():
            for s in (0, 1):
                parent = -1
                done = known = -1
                last = None
                for j, (instant, actions) in enumerate(zip(dates[t], paths[trace], strict=True)):
                    delta = -1 if last is None else instant[s] - last
                    if j == len(levels):
                        levels.append({})
                    query = parent, delta, done, known
                    wait, queue, delay = actions[3 * s:3 * s + 3]
                    here = levels[j]
                    cell = here.setdefault(query, [len(here), wait, 0, 0])
                    check(wait == cell[1], "opposite decisions for identical receipts")
                    cell[2] += count
                    cell[3] |= 1 << s
                    last, parent = instant[s], cell[0]
                    done = wait + queue + 1
                    known = done + delay
        yield key, sum(pairs.values()), levels


def replay(data):
    result = []
    command = [sys.executable, "-I", "-S", "-B", str(Path(__file__).with_name("worker.py").resolve())]
    with subprocess.Popen(command, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as reader:
        def send(message):
            reader.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            reader.stdin.flush()

        try:
            for family, batches, methods in FAMILIES:
                for tag in batches:
                    totals = [0] * 4
                    for key, runs, levels in plan(data, tag, methods.split()):
                        send([family, key])
                        n = kinds = both = waits = 0
                        for depth in levels:
                            send(list(depth))
                            votes = reader.stdout.readline().rstrip("\n")
                            goal = "".join(str(cell[1]) for cell in depth.values())
                            check(votes == goal, ("fresh decisions", tag, key))
                            for idx, actual, copies, mask in depth.values():
                                n += copies
                                kinds += 1
                                both += mask == 3
                                waits += copies * actual
                        send([])
                        counts = (n, kinds, both, waits)
                        result.append([tag, key, runs, *counts])
                        totals = [a + b for a, b in zip(totals, counts)]
                    ref, = read_table(data, tag, "audit")
                    check(totals == [int(ref[k]) for k in
                                     ("local_decisions", "distinct", "both_names", "waits")],
                          ("missing observations", tag))
            send([])
            reader.stdin.close()
            check(reader.stdout.read() == "done\n" and reader.wait() == 0, "reader shutdown")
        finally:
            if reader.poll() is None:
                reader.kill()
    return write("sample rule runs decisions inputs both_names waits", result)
