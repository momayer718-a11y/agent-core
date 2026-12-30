"""One missing tick at every reachable starting point, with matched controls."""

from collections import Counter, defaultdict
from pathlib import Path

from plant import CODES, LAYOUTS, Line, change, common_word, csv, delay, pair, ranks, text, walk

FILES = ("reachable", "events", "net_groups", "recovery", "waits", "witnesses")
MODES = ("known", "lost_request", "lost_reply", "lost_both", "net")
FIELDS = ("cases", "unique_load", "unique_future", "finite_delay", "persistent",
          "certain_queries", "ambiguous_queries", "all_four_known", "all_four_known_persistent")


def possibilities(line, x, u, mode):
    y, actual = line.table[x][u]
    if mode in ("known", "lost_reply"):
        return {actual}
    if mode == "lost_request":
        return {z for r, z in line.table[x] if r == y}
    if mode == "net":
        return {z for r, z in line.table[x] if change(r) == change(y)}
    if mode == "lost_both":
        return {z for r, z in line.table[x]}
    raise ValueError(mode)


def describe(line, rank, actual, options):
    wait = delay(rank, actual, options)
    answer = []
    for u in CODES:
        outputs = {line.table[z][u][0] for z in options}
        answer.append(str(outputs.pop()) if len(outputs) == 1 else "?")
    width = len({line.kind[z] for z in options})
    assert (wait == 0) == (width == 1)
    return len(options), width, wait, "".join(answer)


def record(counts, waits, mode, info):
    physical, future, bound, mask = info
    n = mask.count("?")
    values = (1, physical == 1, future == 1, bound > 0, bound < 0,
              4 - n, n, n == 0, n == 0 and bound < 0)
    counts[mode].update(dict(zip(FIELDS, values, strict=True)))
    waits[mode, bound] += 1


def witness(line, rank, key, selected):
    c, mode, label = key
    x, u, a, b = selected
    prefix, loop, m, n = common_word(line, rank, a, b)
    assert m == walk(line.table, a, prefix)[0] and n == walk(line.table, b, prefix)[0]
    assert walk(line.table, m, loop)[0] == m and walk(line.table, n, loop)[0] == n
    assert walk(line.table, a, prefix + loop)[1] == walk(line.table, b, prefix + loop)[1]
    ending = line.separator(m, n)
    y = walk(line.table, m, ending)[1]
    z = walk(line.table, n, ending)[1]
    assert ending and y[:-1] == z[:-1] and y[-1] != z[-1]
    alternate = min(k for k, (_, state) in enumerate(line.table[x]) if state == b)
    return (c, mode, label, text(x), text(line.prefix[x]), u, alternate, text(a), text(b),
            rank[pair(a, b)], text(prefix), text(loop), text(m), text(n),
            text(ending), text(y), text(z))


def records():
    states = [("layout", "load", "prefix", "future", *(name + str(u) for u in CODES for name in ("out", "to")))]
    cols = ("loads", "futures", "bound", "answers")
    events = [("layout", "before", "input", "reply", "actual", "change",
               *("blind_" + name for name in cols), *("net_" + name for name in cols))]
    groups = [("layout", "before", "change", "options", *cols)]
    examples = [("layout", "mode", "type", "before", "start_path", "input", "alternative",
                 "a", "b", "bound", "approach", "loop", "at_a", "at_b", "test", "out_a", "out_b")]
    counts = defaultdict(Counter)
    waits = Counter()
    for capacity in LAYOUTS:
        line = Line(capacity)
        rank = ranks(line.graph())
        c = text(capacity)
        selected = {}
        for x in line.states:
            before = text(x)
            row = tuple(k for y, z in line.table[x] for k in (y, text(z)))
            states.append((c, before, text(line.prefix[x]), text(line.kind[x]), *row))
            seen = {}
            for u in CODES:
                y, actual = line.table[x][u]
                info = {}
                for mode in MODES:
                    options = possibilities(line, x, u, mode)
                    info[mode] = describe(line, rank, actual, options)
                    record(counts, waits, mode, info[mode])
                    w = info[mode][2]
                    if w:
                        other = min(z for z in options if rank.get(pair(actual, z)) == w)
                        label = "cycle" if w == -1 else "finite"
                        key = c, mode, label
                        if key not in selected or w > selected[key][0]:
                            selected[key] = w, (x, u, actual, other)
                    if mode == "net":
                        d = change(y)
                        value = (" ".join(map(text, sorted(options))), *info[mode])
                        assert seen.setdefault(d, value) == value
                events.append((c, before, u, y, text(actual), change(y), *info["lost_both"], *info["net"]))
            for delta, value in sorted(seen.items()):
                groups.append((c, before, delta, *value))
                record(counts, waits, "net_group", value[1:])
        for key in sorted(selected):
            examples.append(witness(line, rank, key, selected[key][1]))
    modes = (*MODES, "net_group")
    totals = [("mode", *FIELDS)] + [(key, *(counts[key][k] for k in FIELDS)) for key in modes]
    timing = [("mode", "bound", "cases")] + [(*key, n) for key, n in sorted(waits.items())]
    return tuple(map(csv, (states, events, groups, totals, timing, examples)))


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        Path(name + ".csv").write_text(data, encoding="utf-8")
