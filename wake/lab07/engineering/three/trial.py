"""Ordered receipts, reveal and retrospective scoring for synthetic work."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from worlds import ask, episodes, perform, training, unchanged


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def encode(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode("ascii")


def collect(world, worker, decorate):
    cases = list(episodes(world))
    n = len(world.queries)
    history = training(world, decorate)
    init = encode([history, len(cases)])
    stream = sha256(b"H" + init)
    frames, codes, batches = [], [], []
    command = [sys.executable, "-IBS", "-c",
               "import runpy,sys; sys.path.insert(0,'.'); runpy.run_path(sys.argv[1],run_name='__main__')",
               worker]
    with subprocess.Popen(command, cwd=Path(__file__).resolve().parent,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        proc.stdin.write(init)
        proc.stdin.flush()
        for t in range(2 * n + 1):
            # The receipt is immutable and recorded before even selecting q.
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("observer stopped before a complete receipt")
            stream.update(b"P" + line)
            header, new, indices = json.loads(line)
            if t == 0:
                old, fields, methods = header
                require(len(old) == n and len(new) == 1, "initial proposal")
            else:
                require(not header, "changed frozen table")
            codes.extend(new)
            require(len(indices) == len(cases) and all(0 <= i < len(codes) for i in indices), "scope")
            frames.append(tuple(indices))
            if t == 2 * n:
                break
            asks = [ask(case, t, n) for case in cases]
            stream.update(b"Q" + encode(asks))
            events = []
            for case, (query, mode) in zip(cases, asks):
                _, _, _, failure, start = case
                inactive = (1 << failure) if failure >= 0 and t >= start else 0
                y, marks = perform(world, query, mode, inactive)
                events.append((query, mode, y, decorate(world, query, mode, marks, False)))
            batches.append(events)
            message = encode(events)
            stream.update(b"O" + message)
            proc.stdin.write(message)
            proc.stdin.flush()
        proc.stdin.close()
        require(not proc.stdout.read() and proc.wait() == 0, "observer exit")

    # Code zero applies initially. Save only changes in each track, at
    # one-based decision times. The final post-outcome scope has time 2n+1.
    changes = []
    for column in zip(*frames):
        require(column[0] == 0, "initial scope code")
        changes.append([x for t in range(1, len(column)) if column[t] != column[t - 1]
                        for x in (t + 1, column[t])])
    record = dict(queries=world.queries, resources=world.resources, history=history, old=old,
                  fields=fields, methods=methods, codes=codes, changes=changes, sha256=stream.hexdigest())
    return record, batches


def expand(changes, length):
    row = [0] * (length + 1)
    previous = 1
    for time, code in zip(changes[::2], changes[1::2], strict=True):
        require(previous < time <= length + 1, "bad receipt time")
        row[time - 1:] = [code] * (length + 2 - time)
        previous = time
    return row


def counters(methods):
    return dict(runs=0, right=0, wrong=0, pending=0, unanswered=0, indistinguishable=0,
                methods={key: dict(early=0, onsite=0, after=0, never=0, withdrawn=0, full_early=0,
                                   retained=0, false_stops=0, saved=0, residual=0, withheld=0,
                                   held_pending=0, lead={}, scope_numerator=0, quota_numerator=0)
                         for key in methods})


def original(old, events):
    right = wrong = pending = unanswered = 0
    for t, (q, _, outcome, _) in enumerate(events):
        if old[q] is None:
            unanswered |= 1 << t
        elif outcome is None:
            pending |= 1 << t
        elif outcome == old[q]:
            right |= 1 << t
        else:
            wrong |= 1 << t
    return right, wrong, pending, unanswered


def score(record, batches, totals):
    n, length = len(record["queries"]), len(batches)
    span = 1 + 2 * len(record["resources"])
    first_column = len(record["fields"])
    old, codes = record["old"], record["codes"]
    for i, events in enumerate(zip(*batches)):
        right, wrong, pending, unanswered = original(old, events)
        # Main trials fully resolve feedback. The helper above keeps unknowns separate.
        require(not pending and not unanswered, "unresolved first-loss time in main run")
        if i % span == 0:
            twin = events
            require(not wrong, "baseline changed")
        cohort = "error" if wrong else ("quiet" if i % span else "normal")
        table = totals[cohort]
        table["runs"] += 1
        for key, value in zip(("right", "wrong", "pending", "unanswered"),
                              (right, wrong, pending, unanswered)):
            table[key] += value.bit_count()
        ids = expand(record["changes"][i], length)
        bits = [1 << e[0] for e in events]
        if wrong:
            t = (wrong & -wrong).bit_length() - 1
            target = bits[t]
            require(twin[t][:2] == events[t][:2], "changed challenge")
            table["indistinguishable"] += events[:t] == twin[:t]
        for j, method in enumerate(record["methods"], first_column):
            stats = table["methods"][method]
            masks = [codes[index][j] for index in ids]
            held = sum(1 << k for k, bit in enumerate(bits) if bit & masks[k])
            stats["false_stops"] += (held & right).bit_count()
            stats["retained"] += (right & ~held).bit_count()
            stats["saved"] += (held & wrong).bit_count()
            stats["residual"] += (wrong & ~held).bit_count()
            stats["held_pending"] += (held & pending).bit_count()
            stats["withheld"] += (held & ~unanswered).bit_count()
            if not wrong:
                continue
            stats["scope_numerator"] += 2 * masks[t].bit_count()
            stats["quota_numerator"] += held.bit_count()
            if masks[t] & target:
                stats["early"] += 1
                stats["full_early"] += masks[t].bit_count() == n
                start = t
                while start and masks[start - 1] & target:
                    start -= 1
                gap = str(t - start)
                stats["lead"][gap] = stats["lead"].get(gap, 0) + 1
            else:
                stats["withdrawn"] += any(m & target for m in masks[:t])
                stats["after" if any(m & target for m in masks[t + 1:]) else "never"] += 1


def run(worlds, worker="watch.py", decorate=unchanged):
    records, tables = [], None
    for world in worlds:
        record, batches = collect(world, worker, decorate)
        if tables is None:
            n = len(world.queries)
            tables = {name: counters(record["methods"]) for name in ("error", "quiet", "normal")}
        require(len(world.queries) == n, "mixed task counts")
        score(record, batches, tables)
        records.append(record)
    expected = sum(4 * n * (1 + 2 * len(r["resources"])) for r in records)
    require(sum(t["runs"] for t in tables.values()) == expected, "runs")
    for name, table in tables.items():
        require(sum(table[k] for k in ("right", "wrong", "pending", "unanswered")) ==
                table["runs"] * 2 * n, "events")
        for stats in table["methods"].values():
            require(stats["false_stops"] + stats["retained"] == table["right"], "correct counts")
            require(stats["saved"] + stats["residual"] == table["wrong"], "wrong counts")
            if name == "error":
                require(sum(stats[k] for k in ("early", "onsite", "after", "never")) == table["runs"],
                        "first error timing")
    return dict(worlds=len(records), queries=n, control_denominator=2 * n, cohorts=tables), records
