"""One slower batch. Every occurrence, value, local stamp and call stays fixed."""

from itertools import product

import plant
from experiment import Record, SYMBOLS, aligned, recipient, tab

FIELDS = "slot world offset mask local literal known at1 at2 at5"


def payload(t, mask):
    # Standard arrival t+1. At collector cut r, only seen == r-1 is new.
    if t == -1:
        return ()
    if t == 1:
        return tuple((1, col) for col in range(4) if not mask & 2**col)
    late = tuple((1, col) for col in range(4) if mask & 2**col) if t == 3 else ()
    return late+tuple((t, col) for col in range(4))


def sample(stage, machine):
    worlds = list(product(plant.LOADS, plant.LOADS, plant.GATES))
    rows = list(product(range(448), range(3), range(16)))
    previous = [[(0, 0, 0, 0)]*448]
    send = {(t, mask): payload(t, mask) for t in range(-1, 23) for mask in range(16)}
    table = plant.old_table(machine)
    book = Record()
    book.put(0, "freeze", [table, len(rows)])
    decisions = [["", "", "", []] for slot in rows]
    trials = plant.live(stage, machine)
    history = [[[[0, 0, 2] for _ in range(4)] for mask in range(16)] for w in worlds]
    with recipient(len(rows)) as ask:
        for r in plant.TIMES:
            batches = []
            benchmark = []
            for world, off, mask in rows:
                new = send[r-2, mask]
                batches.append([(ch, 100+t+plant.OFFSETS[off][ch], previous[t][world][ch])
                                for t, ch in new])
                if off == 0:
                    known = [(ch, t, previous[t][world][ch]) for t, ch in new]
                    benchmark.append(aligned(history[world][mask], known))
            msg = {"before": r, "batches": batches}
            answers = ask(msg)
            known = [benchmark[16*w+mask] for w, off, mask in rows]
            book.put(r, "before", [msg, answers, known])
            frame = next(trials)
            y = []
            for a, b, gate in worlds:
                item = frame[a, b]
                y.append((*item[:3], plant.output(gate, *item)))
            if r == 1:
                assert set(y) == {(1, 1, 1, 1)}
            book.put(r, "reveal", [r % 4, y])
            previous.append(y)
            for (local, literal, domain, _, _), calibrated, row in zip(
                    answers, known, decisions, strict=True):
                row[0] += SYMBOLS[local]
                row[1] += SYMBOLS[literal]
                row[2] += SYMBOLS[calibrated]
                digits = "".join(str((domain >> (3*j)) & 7) for j in range(4))
                if r in (1, 2, 5):
                    row[3].append(digits)
                else:
                    assert row[3][-1] == digits
    return tab(FIELDS, ((idx, *row, *item[:3], *item[3])
                        for idx, (row, item) in enumerate(zip(rows, decisions, strict=True)))), book.rows


def outputs():
    from pulse_score import summarize
    files, entries = {}, []
    for stage, kind in product(("dev", "test"), ("queue", "cool")):
        name = f"pulse_{stage}_{kind}.csv"
        files[name], log = sample(stage, kind)
        entries.extend((stage, kind, *event) for event in log)
    files["pulse_log.csv"] = tab("stage machine round phase bytes digest", entries)
    files.update(summarize(files))
    return files
