"""Commit to one answer per trial before observing its next receipt."""

from collections import Counter, defaultdict
from itertools import combinations, product
import csv as csv_module
import json
from pathlib import Path
import subprocess
import sys

from plant import CODES, EMPTY, LAYOUTS, Line, change, csv, text, walk
from train import deployment, tag

FILES = ("scores", "totals", "cases", "compare", "collisions")
ROOT = Path(__file__).resolve().parent
OBSERVED = ("common", "majority", "stock", "clean", "gap", "net", "reverse")
KNOWN = ("model", "model_gap", "model_net")
TIMES = range(11, 21)
ORDER = tuple(sorted(range(len(LAYOUTS)), key=deployment))


def words():
    return tuple(w for w in product(CODES, repeat=5) if len(set(w)) > 1)


def select(rule, mode):
    if mode in ("common", "majority"):
        return rule[mode]
    return {name: [p for p in rule[name] if mode != "stock" or p[0] == p[1] == 0]
            for name in ("in", "out")}


def observed(mode, log, u):
    if mode in ("common", "majority"):
        return "", u, None
    if mode in ("gap", "net"):
        return log[:10] + "?" + log[11:], u, change(int(log[10])) if mode == "net" else None
    if mode == "reverse":
        return log[::-1], u, None
    return log, u, None


def initial(line, word, mode):
    x, received = walk(line.table, EMPTY, word * 2)
    y, actual = line.table[x][word[0]]
    if mode == "model_gap":
        options = {z for _, z in line.table[x]}
    elif mode == "model_net":
        options = {z for r, z in line.table[x] if change(r) == change(y)}
    else:
        options = {actual} if mode == "model" else None
    return actual, text(received) + str(y), options


def known(table, options, u):
    values = {table[z][u][0] for z in options}
    return str(values.pop()) if len(values) == 1 else "?"


def ask(worker, rule, questions):
    # Multiplicity, layout, ordering of distinct questions and identity are withheld.
    unique = sorted(set(questions))
    print(json.dumps([rule, unique], separators=(",", ":")), file=worker.stdin, flush=True)
    answer = worker.stdout.readline().rstrip("\n")
    if len(answer) != len(unique) or set(answer) - set("0123?"):
        raise ValueError("invalid response batch")
    lookup = dict(zip(unique, answer, strict=True))
    return "".join(lookup[q] for q in questions)


def trial(i, mode, scripts, worker, frozen, control, selected):
    c = LAYOUTS[i]
    line_table = Line(c)
    runs = [initial(line_table, word, mode) for word in scripts]
    table = line_table.table
    rule = select(frozen[tag(i)], mode) if worker else None
    for t in TIMES:
        inputs = [word[t % 5] for word in scripts]
        if worker:
            questions = [observed(mode, log, u) for (_, log, _), u in zip(runs, inputs, strict=True)]
            answers = ask(worker, rule, questions)
        else:
            answers = "".join(known(table, opts, u) for (_, _, opts), u in zip(runs, inputs, strict=True))
        if mode == "clean":
            control[i, t] = answers
        counts = [0] * 6
        changed = 0
        for j, (x, log, options) in enumerate(runs):
            u = inputs[j]
            prediction = answers[j]
            # Reveal only after collecting every answer for this tick.
            y, z = table[x][u]
            outcome = 2 if prediction == "?" else int(prediction != str(y))
            counts[outcome] += 1
            if u:
                counts[3 + outcome] += 1
            if mode in ("gap", "net", "reverse"):
                changed += int(prediction != control[i, t][j])
            key = mode, text(c), outcome
            if key not in selected:
                selected[key] = (t+1, text(scripts[j]), log, u, prediction, y)
            if options is not None:
                options = {table[v][u][1] for v in options if table[v][u][0] == y}
                if z not in options:
                    raise ValueError("model discarded the true state")
            runs[j] = z, log + str(y), options
        if sum(counts[:3]) != len(scripts):
            raise ValueError("incomplete trial")
        yield [mode, text(c), deployment(i), t+1, *counts, changed if mode in ("gap", "net", "reverse") else ""]


def compare_worlds(scripts):
    groups = defaultdict(list)
    with (ROOT / "cohorts.csv").open(encoding="utf-8") as source:
        for row in csv_module.DictReader(source):
            groups[row["first_identical_tapes"]].append(tuple(map(int, row["layout"])))
    out = [("left", "right", "scripts", "shared_queries", "different", "first_word",
            "tick", "common_replies", "query", "left_reply", "right_reply")]
    for group in groups.values():
        lines = {c: Line(c).table for c in group}
        for a, b in combinations(group, 2):
            shared = mismatches = 0
            witness = None
            for w in scripts:
                x = z = EMPTY
                same = ""
                for t in range(21):
                    u = w[t % 5]
                    p, x = lines[a][x][u]
                    q, z = lines[b][z][u]
                    if t in TIMES:
                        shared += 1
                        if p != q:
                            mismatches += 1
                            if witness is None:
                                witness = (text(w), t+1, same, u, p, q)
                    if p != q:
                        break
                    same += str(p)
            out.append((text(a), text(b), len(scripts), shared, mismatches, *(witness or ("",) * 6)))
    return csv(out)


def records():
    scripts = words()
    frozen = json.loads((ROOT / "frozen.json").read_text(encoding="utf-8"))
    cols = ("correct", "wrong", "unanswered", "active_correct", "active_wrong", "active_unanswered")
    rows = [("mode", "layout", "deploy", "tick", *cols, "unlike_clean")]
    totals = [("mode", *cols)]
    comparisons = [("layout", "capacities_ge_two", "mode", "extra_correct", "extra_wrong", "passed")]
    cases = [("mode", "layout", "outcome", "tick", "word", "unmasked_prefix", "query", "predicted", "actual")]
    control, selected = {}, {}
    totals_by_layout = defaultdict(Counter)
    for mode in OBSERVED + KNOWN:
        cmd = [sys.executable, "-I", "-B", str(ROOT / "reader.py")]
        if mode in OBSERVED:
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
                for i in ORDER:
                    rows.extend(trial(i, mode, scripts, child, frozen, control, selected))
                child.stdin.close()
                if child.wait():
                    raise RuntimeError("prediction worker failed")
        else:
            for i in ORDER:
                rows.extend(trial(i, mode, scripts, None, frozen, control, selected))
        total = Counter()
        for row in rows[1:]:
            if row[0] == mode:
                counts = dict(zip(cols, row[4:10], strict=True))
                total.update(counts)
                totals_by_layout[mode, row[1]].update(counts)
        totals.append((mode, *(total[key] for key in cols)))
    for c in LAYOUTS:
        base = totals_by_layout["common", text(c)]
        for mode in ("clean", "gap", "net", "reverse", "majority"):
            values = totals_by_layout[mode, text(c)]
            dc = values["correct"] - base["correct"]
            dw = values["wrong"] - base["wrong"]
            comparisons.append((text(c), int(min(c) >= 2), mode, dc, dw, int(dc > 0 and dw <= 0)))
    for (mode, c, status), data in sorted(selected.items()):
        cases.append((mode, c, cols[status], *data))
    return csv(rows), csv(totals), csv(cases), csv(comparisons), compare_worlds(scripts)


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        (ROOT / (name + ".csv")).write_text(data, encoding="utf-8")
