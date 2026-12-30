"""Rebuild the observed columns with countdowns and direct history queries.

No simulator, learned observer, online cadence function or scoring imports.
"""

import csv
from hashlib import sha256
from itertools import product, islice
import json
from pathlib import Path


PORTS = "ABC"
BITS = (1, 2, 4)
PRE = ("wall", "unknown", "learn_loop", "learn_bath", "capacity", "after")
MORE = ("until_empty", "until_move", "inventory")
WARM = "ABCABC"


def records(filename):
    with open(filename + ".csv", encoding="ascii", newline="") as f:
        yield from csv.DictReader(f)


def equal(got, want, where):
    if got != want:
        raise ValueError((where, got, want))


def orders(n):
    for letters in product(PORTS, repeat=n):
        if n == 6 and any(letters.count(q) != 2 for q in PORTS):
            continue
        if n == 9 and sorted(letters.count(q) for q in PORTS) != [1, 3, 5]:
            continue
        yield "".join(letters)


def physical(word, kind, mode="steady", target="-"):
    """One shift register per loop. A bath has just a timer and a load."""
    load = [0] * 3
    timer = [0] * 3
    colors, clears, pulses, full = "", "", "", ""
    for t, q in enumerate(word):
        i = PORTS.index(q)
        full += str(sum(b for b, n in zip(BITS, load) if n == 3))
        substitute = load[i] == 3 or (mode == "swap" and t == len(word) - 1)
        colors += ("gbr" if substitute else "rgb")[i]
        if load[i] < 3:
            h = 1
            if t >= 6 and q == target:
                h = 2 if mode == "mild" else 4
            if kind == "loop":
                # Bit zero is due at the end of this tick.
                if timer[i] & (1 << h):
                    raise ValueError("overlapping deadlines in fixed period")
                timer[i] |= 1 << h
            elif not load[i]:
                timer[i] = h + 1
            load[i] += 1
        empty = made_progress = 0
        for j, bit in enumerate(BITS):
            before = load[j]
            if kind == "loop":
                timer[j] >>= 1
                load[j] = timer[j].bit_count()
            elif before:
                timer[j] -= 1
                if timer[j] == 0:
                    load[j] = 0
            if before > load[j]:
                if load[j]:
                    made_progress += bit
                else:
                    empty += bit
        clears += str(empty)
        pulses += str(made_progress)
    return colors, clears, pulses, full


def histories(word, colors, clear, pulse, full, extra):
    """Compute warnings from the substring since the last clear, without latches."""
    names = PRE + (MORE if extra else ())
    result = dict.fromkeys(names + ("site",), "")
    prior = "".join("rgb"[PORTS.index(q)] for q in word)
    ends = {q: [-1] + [j for j, d in enumerate(clear) if int(d) & bit]
            for q, bit in zip(PORTS, BITS)}
    for t, current in enumerate(word):
        wall = unseen = quiet = elapsed = filled = after = wait = brief = 0
        for q, bit in zip(PORTS, BITS):
            prev = max(tick for tick in ends[q] if tick < t)
            if prev == -1:
                unseen += bit
            elif prev < t - 4:
                wall += bit
            if any(word[j] == q and colors[j] != prior[j] for j in range(t)):
                after += bit
            first = word.find(q, prev + 1, t)
            if first == -1:
                continue
            segment = word[first:t]
            uses = segment.count(q)
            if uses >= 3:
                filled += bit
            if uses < len(segment):
                quiet += bit
            if len(segment) > 1:
                elapsed += bit
                if extra:
                    if any(not (int(d) & bit) for d in pulse[first+1:t]):
                        wait += bit
                    if not (int(pulse[t-1]) & bit):
                        brief += bit
        masks = (wall, unseen, quiet, elapsed, filled, after)
        if extra:
            masks += (wait, brief, int(full[t]))
        for name, marker in zip(names, masks, strict=True):
            result[name] += str(marker)
        result["site"] += "1" if filled & BITS[PORTS.index(current)] else "0"
    result.update(requests=word, old=prior, visible=colors, clear=clear)
    if extra:
        result["motion"] = pulse
    return result


def check_training():
    originals = records("old")
    extended = records("old_motion")
    learned = json.loads(Path("frozen.json").read_bytes())
    joint = json.loads(Path("motion.json").read_bytes())
    for source in ("loop", "bath"):
        values = {q: set() for q in PORTS}
        gaps = {q: [] for q in PORTS}
        contexts = ("00", "01", "10", "11")
        counts, flow = [{q: {k: [0, 0] for k in contexts} for q in PORTS} for _ in range(2)]
        for word in orders(6):
            colors, clear, pulse, _ = physical(word, source)
            old = dict(origin=source, word=word, colors=colors, clears=clear)
            equal(next(originals), old, "normal history")
            equal(next(extended), dict(**old, motion=pulse), "normal with pulses")
            for q, c in zip(word, colors):
                values[q].add(c)
            for q, bit in zip(PORTS, BITS):
                reset = [j for j, m in enumerate(clear) if int(m) & bit]
                gaps[q].extend(b - a for a, b in zip(reset, reset[1:]))
                for t in range(6):
                    last = max((u for u in reset if u < t), default=-1)
                    key = str(int(q in word[last+1:t])) + str(int(q == word[t]))
                    counts[q][key][int(t in reset)] += 1
                    flow[q][key][int(t in reset or bool(int(pulse[t]) & bit))] += 1
        expected = {q: [k for k in contexts if counts[q][k][0] == 0 and counts[q][k][1]]
                    for q in PORTS}
        model = dict(colors={q: "".join(values[q]) for q in PORTS}, counts=counts,
                     expected=expected, intervals={q: max(gaps[q]) for q in PORTS})
        equal(learned[source], model, source)
        equal(joint["counts"][source], flow, "joint flow")
        for q in PORTS:
            equal([k for k in contexts if flow[q][k][1] and not flow[q][k][0]],
                  joint["expected"][q], "common relation")
    equal([next(originals, None), next(extended, None)], [None, None], "surplus training rows")
    print("independent old work and fitted tables", 180, flush=True)


def scenarios(n):
    for word in orders(n):
        for kind in ("loop", "bath"):
            yield word, kind, "steady", "-"
            yield word, kind, "swap", "-"
            for m in ("mild", "slow"):
                for q in PORTS:
                    yield word, kind, m, q


def check_journal(lines, extra):
    digest = sha256()
    masks = PRE + (MORE if extra else ())
    returns = ("visible", "clear", "motion") if extra else ("visible", "clear")
    for j in range(len(lines[0]["requests"])):
        for tag, cols in [("P", masks), ("Q", ("requests",)), ("S", ("old", "site")), ("R", returns)]:
            payload = "".join(row[col][j] for row in lines for col in cols)
            digest.update((tag + payload + "\n").encode("ascii"))
    return digest.hexdigest()


def check_deployment(stage):
    extra = stage == "hold"
    length = 9 if extra else 7
    start, = records(stage + "_start")
    files = ["pre", "at", "seen"] + (["added"] if extra else [])
    streams = [records(stage + "_" + name) for name in files]
    schedule = scenarios(length)
    cases = batches = pairs = 0
    for receipt in records(stage + "_batches"):
        cases_in_batch = list(islice(schedule, 512))
        equal(receipt["offset"], str(cases), "batch start")
        equal(receipt["runs"], str(len(cases_in_batch)), "batch size")
        lines = []
        for word, kind, mode, port in cases_in_batch:
            observed = {}
            for stream in streams:
                part = next(stream)
                equal(part.pop("case"), str(cases), "case key")
                observed.update(part)
            equal([observed.pop(k) for k in ("kind", "change", "target")],
                  [kind, mode, port], "scope")
            word = WARM + word
            expected = histories(word, *physical(word, kind, mode, port), extra)
            equal(start, {k: v[:6] for k, v in expected.items()}, "warm-up")
            equal(observed, {k: v[6:] for k, v in expected.items()}, (stage, cases))
            if mode == "steady":
                normal = observed
            if mode == "swap":
                for name in observed:
                    if name == "visible":
                        equal(observed[name][:-1], normal[name][:-1], "past before swap")
                        equal(observed[name][-1] == normal[name][-1], False, "last swap")
                    else:
                        equal(observed[name], normal[name], "paired swap " + name)
                pairs += 1
            lines.append({k: start[k] + v for k, v in observed.items()})
            cases += 1
        equal(check_journal(lines, extra), receipt["digest"], (stage, batches))
        batches += 1
    for stream in [schedule, *streams]:
        equal(next(stream, None), None, "surplus data")
    equal((cases, pairs, batches), (48384, 6048, 95) if extra else (34992, 4374, 69), stage)
    print("independent chronology", stage, cases, "pairs", pairs, "journals", batches, flush=True)


if __name__ == "__main__":
    check_training()
    for cohort in ("dev", "hold"):
        check_deployment(cohort)
