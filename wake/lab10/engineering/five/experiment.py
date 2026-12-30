"""Generate complete boards and paired interventions, returning only in-memory tables."""

from collections import Counter, defaultdict
import csv
import io

from arena import scenes, run, first_waits, single, view
from costs import account, facts, score, rotate, METRICS, word
from local import immediate, fixed, erase, mismatch, learn


def table(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode("ascii")


def impact(scene, base, pulse, when, owner, index):
    """One focal wait compared to all-now. Positive quantities are ticks saved."""
    early, late, clean = [[[], []] for _ in range(3)]
    last = -1
    arrivals = sorted((t, p, i) for p, stream in enumerate(scene.arrivals)
                      for i, t in enumerate(stream))
    for t in sorted(set(x[0] for x in arrivals)):
        clear = last <= t
        for at, p, j in arrivals:
            if at != t:
                continue
            x, y = base.starts[p][j], pulse.starts[p][j]
            last = max(last, x + 1, y + 1)
            if (p, j) == (owner, index):
                continue
            side = int(p != owner)
            if t <= when:
                early[side].append(x - y)
            else:
                late[side].append(x - y)
                if clear:
                    clean[side].append(x - y)

    row = {"focal": base.starts[owner][index] - pulse.starts[owner][index]}
    for name, group in zip(("early", "late", "clear"), (early, late, clean)):
        for who, deltas in zip(("own", "other"), group):
            key = name + "_" + who
            row[key + "_n"] = len(deltas)
            row[key + "_f"] = sum(v > 0 for v in deltas)
            row[key + "_s"] = sum(v < 0 for v in deltas)
            row[key + "_net"] = sum(deltas)
    return row


def tally(keys, arm, row):
    counter = keys[arm]
    counter["n"] += 1
    counter.update({k: row[k] for k in METRICS})
    counter["no_wait"] += row["first"] == ""
    counter["identical"] += row["gain"] == row["loss"] == ""
    counter["closed"] += row["closed"]
    counter["end"] += row["end"]
    for k in ("outside", "queue", "service", "total", "late"):
        counter[k] += row[k + "_a"] + row[k + "_b"]
    for ch, name in (("f", "faster"), ("s", "slower")):
        counter[name] += (row["delta_a"] + row["delta_b"]).count(ch)


def boards(label, period, size, expected, revision=None):
    controls = {"now": immediate, "fixed": fixed, "erase": erase,
                "mismatch": mismatch, "learn": learn}
    if revision is not None:
        controls["revision"] = revision
    tables = defaultdict(list)
    totals = defaultdict(lambda: defaultdict(Counter))
    for scene in scenes(label.upper()[0], period, size):
        group = totals[scene.gate]
        subject = {"case": scene.key, "gate": scene.gate, "phase": scene.phase,
                   "a": word(scene.arrivals[0]), "b": word(scene.arrivals[1])}
        tables["cases"].append(subject)
        base = run(scene, immediate)
        base_stats, _ = account(scene, base)
        for name, fn in controls.items():
            act = run(scene, fn) if name != "now" else base
            if name == "erase" and act != base:
                raise ArithmeticError("erased memory changed the baseline")
            row, stats = facts(scene, act, base, base_stats)
            tables[name].append(row)
            tally(group, name, row)
            if name in ("learn", "revision"):
                shifted = rotate(scene, act, base, base_stats)
                if any(int(shifted[k + "_bits"][1:], 16) % 2 != row[k] for k in METRICS[:-1]):
                    raise ArithmeticError("unrotated schedule differs")
                tables[name + "_shift"].append(shifted)
            if name != "learn":
                continue
            for at, p, j in first_waits(scene, act):
                key = {"at": at, "who": p, "idx": j}
                edit = run(scene, learn, edit=(p, j))
                if edit.waits[p][j] or any(
                    edit.waits[q][i] != act.waits[q][i] for q, seq in enumerate(scene.arrivals)
                    for i, t in enumerate(seq) if t <= at and (q, i) != (p, j)
                ):
                    raise ArithmeticError("memory edit missed the first fork")
                lo, hi = edit.edit[-2:]
                modified = view(scene, edit, p, j)[1]
                ordered = int(all(x < y for x, y in zip(modified, modified[1:])))
                record, edited = facts(scene, edit, base, base_stats)
                tally(group, "edit", record)
                slower = any(x > y for a, b in zip(edit.starts, act.starts)
                             for x, y in zip(a, b))
                comps = score(stats, edited, slower)
                extra = {"versus_" + k: v for k, v in zip(METRICS, comps)}
                tables["edit"].append(record | key | {"lo": lo, "hi": hi, "ordered": ordered} | extra)
                pulse = single(scene, p, j)
                receipt, _ = facts(scene, pulse, base, base_stats)
                tally(group, "pulse", receipt)
                tables["pulse"].append(receipt | key)
                detail = impact(scene, base, pulse, at, p, j)
                if receipt["net"] != detail["focal"] + sum(
                        v for k, v in detail.items() if k.endswith("_net") and not k.startswith("clear")):
                    raise ArithmeticError("missing cost")
                tables["effects"].append({"case": scene.key} | key | detail)
    if len(tables["cases"]) != expected:
        raise ArithmeticError("incomplete boards")
    for gate, groups in totals.items():
        for arm, counter in groups.items():
            tables["totals"].append({"gate": gate, "arm": arm, **counter})
    return {label + "_" + key + ".csv": table(rows) for key, rows in tables.items()}


def development():
    return boards("dev", 8, 2, 2400)
