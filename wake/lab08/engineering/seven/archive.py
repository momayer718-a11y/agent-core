"""Encode each physical trajectory, bill it and score each decision."""

from collections import Counter, defaultdict
import csv
from io import StringIO

from habitspan import spans
from plant import clocks, favorable, require


class Sheet:
    def __init__(self, columns):
        self.names = columns.split()
        self.file = StringIO(newline="")
        self.out = csv.writer(self.file, lineterminator="\n")
        self.out.writerow(self.names)

    def append(self, *values):
        require(len(values) == len(self.names), self.names)
        self.out.writerow(values)

    def text(self):
        return self.file.getvalue()


def digits(items):
    return "".join(map(str, items))


def last_five(tape):
    return digits(r[0] for r in tape[-5:])


def segments(word):
    rows = [{"id": str(i), "base": 1, "actual": int(w)} for i, w in enumerate(word)]
    runs = spans(rows)["runs"]
    return len(runs), sum(r["single"] for r in runs), sum(len(r["ids"]) > 1 for r in runs), \
        sum(r["before"] == "edge" or r["after"] == "edge" for r in runs)


def bill(items, tape, ref, upper):
    # Always store P then F internally. First column at publication is A.
    totals = [[0] * 12 for _ in range(2)]
    bad = down = later = False
    exit_win = 0
    for i, (a, t, b, optimal) in enumerate(zip(items, tape, ref, upper, strict=True)):
        done, exit_at = clocks(a, t)
        keep, baseline = clocks(a, b)
        best, _ = clocks(a, optimal)
        for k, (release, ready) in enumerate(((a.start_p, a.ready_p), (a.start_f, a.ready_f))):
            row = totals[k]
            cost = done[k] - ready
            row[0] += cost
            row[1] += done[k] - release
            row[2] += exit_at[k] - release
            row[3] = max(row[3], cost)
            row[4] += int(cost > 4)
            row[5] += t[1 + k]
            row[6] += t[3 + k]
            row[7] += keep[k] - done[k]
            row[8] += baseline[k] - exit_at[k]
            if 12 <= i < len(items) - 5:
                row[9] += keep[k] - done[k]
                row[10] += done[k] - best[k]
            if i >= len(items) - 5:
                row[11] += keep[k] - done[k]
            bad |= done[k] > keep[k]
            later |= exit_at[k] > baseline[k]
            down |= t[3 + k] > b[3 + k]
        exit_win += int(i >= len(items) - 5 and exit_at[1] < baseline[1])
    return totals, int(bad), int(later), int(down), exit_win


MONEY = "ready travel exit worst late queue pickup save out_save prep_save prep_room end_save".split()
KEYS = ("runs singles multi edge catch misuse miss fit first_y harm later more_queue "
        "exit_wins strict stable_queue two_exits save_p save_f out_p out_f "
        "prep_p prep_f room_p room_f tail_p tail_f").split()


def classify(items, tape, base, best):
    want, word = last_five(best), last_five(tape)
    counts = segments(word)
    hits = sum(y == w == "0" for y, w in zip(want, word))
    mistakes = word.count("0") - hits
    misses = want.count("0") - hits
    payments, bad, late, down, wins = bill(items, tape, base, best)
    fit = int(word == want)
    strict = int(fit and want == "10101" and counts[1] == 2 and not bad and not late)
    scores = (*counts, hits, mistakes, misses, fit, int(word[1] == want[1]),
              bad, late, down, wins, strict, strict * (1 - down), strict * (wins == 2),
              *(row[k] for k in (7, 8, 9, 10, 11) for row in payments))
    return word, payments, dict(zip(KEYS, scores, strict=True))


def dimensions(meta, want):
    yield "all", "*"
    yield "target", want
    for col in ("prefix", "tempo", "first", "wire"):
        yield col, meta[col]
    yield "history", str(meta["prefix"]) + "." + want
    yield "pace", str(meta["tempo"]) + "." + want


class Archive:
    def __init__(self, tag, meta_names):
        self.tag = tag
        self.tables = {
            "cases": Sheet("id " + meta_names + " plan target usefulP usefulF"),
            "journeys": Sheet("plan starts_ready_meters"),
            "traces": Sheet("tape wait_press_collection"),
            "runs": Sheet("id rule tape word " + " ".join(KEYS[:16])),
            "bills": Sheet("id rule " + " ".join(k + name for name in "AB" for k in MONEY)),
            "edits": Sheet("id pos records quick live yes reason wait empty flips swap shift"),
        }
        self.routes = {}
        self.tapes = {}
        self.tally = defaultdict(Counter)

    def remember(self, items, pool, table, encoding):
        if items not in pool:
            index = len(pool)
            pool[items] = index
            self.tables[table].append(index, "/".join(encoding(x) for x in items))
        return pool[items]

    def record(self, i, meta, items, paths, edits):
        def encode(a):
            return ".".join(map(str, (*a[:4], *a.meters)))
        code = self.remember(items, self.routes, "journeys", encode)
        base, best = paths["keep"], paths["oracle"]
        want = digits(favorable(a) for a in items[-5:])
        require(want == last_five(best), "wrong baseline history")
        benefit = [0, 0]
        for j in range(4, 12):
            b = clocks(items[j], base[j])
            n = clocks(items[j], paths["now"][j])
            require(all(y >= x for x, y in zip(b[0] + b[1], n[0] + n[1])), "not useful")
            for k in (0, 1):
                benefit[k] += n[0][k] - b[0][k]
        require(min(benefit) > 0, "old habit")
        self.tables["cases"].append(i, *meta.values(), code, want, *benefit)
        for rule, tape in paths.items():
            serial = self.remember(tape, self.tapes, "traces", digits)
            w, paid, scores = classify(items, tape, base, best)
            self.tables["runs"].append(i, rule, serial, w, *(scores[k] for k in KEYS[:16]))
            a = meta["first"]
            self.tables["bills"].append(i, rule, *paid[a], *paid[1 - a])
            for key, level in dimensions(meta, want):
                self.tally[rule, key, str(level)].update(scores, n=1)
        for pos, row in enumerate(edits):
            self.tables["edits"].append(i, pos, *row)

    def result(self):
        table = self.tables["summary"] = Sheet("rule factor level n " + " ".join(KEYS))
        for dims, s in sorted(self.tally.items()):
            table.append(*dims, s["n"], *(s[k] for k in KEYS))
        return {self.tag + "_" + k + ".csv": t.text() for k, t in self.tables.items()}
