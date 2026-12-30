"""Paired comparisons on archived transfer tracks. No new observation requests."""

from collections import Counter
import json
from pathlib import Path

from plant import ENGINES
from score import require
from transfer import words

HERE = Path(__file__).resolve().parent


def tracks(name):
    for path in sorted(HERE.glob(name + "_*.jsonl")):
        with path.open("rb") as stream:
            for line in stream:
                batch = json.loads(line)
                for gate, clock, _, rows in batch["tracks"]:
                    decisions = [batch["codes"][r[-1]] for r in rows]
                    yield gate, clock, [row[:-1] for row in rows], decisions


def exchange(v):
    if v < 0:
        return v
    return v & ~3 | (v & 1) << 1 | (v & 2) >> 1


def mirror(d):
    return [exchange(d[0]), d[2], d[1], d[4], d[3], d[6], d[5], *(exchange(x) for x in d[7:])]


def compare_stations(clear):
    letters = {x: i for i, x in enumerate(words())}
    count = Counter()
    samples = {}
    for pattern, number in letters.items():
        opposite = letters[tuple((b, a) for a, b in pattern)]
        for start in range(2):
            base = 10 * number + 5 * start
            for g in range(5):
                alt = 10 * opposite + 5 * start + (1 - g if g < 2 else g)
                _, clock, rows, advice = clear[base + g]
                _, clock2, rows2, advice2 = clear[alt]
                require(clock == clock2, "mirrored clocks")
                for a, b, d, e in zip(rows, rows2, advice, advice2, strict=True):
                    require([a[0], a[2], a[1], a[4], a[3], a[5], a[6], exchange(a[7]), a[8]] == b,
                            "station exchange")
                    require(mirror(d) == e, "advice exchange")
                count["mirror_tracks"] += 1

            # Change ONLY which station supplies the outside. Prior to the
            # earlier T, the two take times are the only possible difference.
            _, ta, left, dl = clear[base]
            _, tb, right, dr = clear[base + 1]
            count["direct_pairs"] += 1
            available = [t for t in (ta[0], tb[0]) if t is not None]
            if not available:
                count["neither_late"] += 1
                continue
            t = min(available)
            cut = 4 * (t - 1)
            def prefix(rows):
                return [(i, row[6]) for i, row in enumerate(rows[:t - 1]) if 0 <= row[6] < cut]
            same = prefix(left) == prefix(right)
            require(all(a[:5] == b[:5] for a, b in zip(left, right)), "matched job calendars")
            if not same:
                count["observable_split"] += 1
                continue
            require(dl[:t] == dr[:t], "different advice on identical observations")
            count["same_before_first_loss"] += 1
            if ta[0] != tb[0]:
                count["same_but_outcomes_differ"] += 1
                if "opposite" not in samples:
                    samples["opposite"] = dict(left=base, right=base + 1, first_left=ta[0], first_right=tb[0],
                                               request=left[t - 1][0], outside_prefix=prefix(left),
                                               durations=left[t - 1][3:5])
    return dict(count), samples


def timing(clear, other, mode):
    counts = Counter()
    for (g, c, rows, old), (h, k, changes, new) in zip(clear, other, strict=True):
        require(g == h and c[:6] == k[:6], "changed physical case")
        if mode == "names":
            require(rows == changes and old == new and c == k, "rename")
        for r, s, d, e in zip(rows, changes, old, new, strict=True):
            require(r[0] == s[0] and r[3:6] == s[3:6] and r[7:] == s[7:], "changed physical outcomes")
            if mode == "noise":
                require(r[6] == s[6], "noise timing")
            else:
                require(r[1:3] == s[1:3], "changed loads")
            slot = 15 + r[0]
            truth = r[7] + 4 * (r[5] > 5)
            counts["requests"] += 1
            counts["correct_became_wrong"] += d[slot] == truth and e[slot] >= 0 and e[slot] != truth
            counts["correct_now_unanswered"] += d[slot] == truth and e[slot] < 0
            counts["new_correct"] += d[slot] < 0 and e[slot] == truth
            counts["new_wrong"] += d[slot] < 0 and e[slot] >= 0 and e[slot] != truth
            counts["held_now_but_timely"] += e[slot] >= 4 and r[5] <= 5
    return dict(counts)


def shadow(clear, other):
    counts, examples = Counter(), {}
    for j, (gate, clock, rows, decisions) in enumerate(other):
        i = (j // 2) * 5 + j % 2
        source, original, actual, advice = clear[i]
        require(source in (0, 1) and gate == 4 and clock[0] == original[0], "wrong pairs")
        require(advice == decisions, "common driver changed advice")
        counts["same_tracks"] += 1
        for t, (x, y, d) in enumerate(zip(actual, rows, advice, strict=True), 1):
            require(x[:7] == y[:7] and x[7:] == [1 << source, 1] and y[7:] == [0, 0],
                    "common driver counterfactual")
            g = d[15 + x[0]]
            counts["identical_requests"] += 1
            counts["externally_late"] += x[5] > 5
            if g < 0:
                counts["unanswered"] += 1
                continue
            counts["direct_correct"] += g % 4 == x[7]
            counts["copy_wrong"] += g % 4 != y[7]
            counts["correct_deadline"] += (g >= 4) == (x[5] > 5)
            counts["unique_visible_station"] += d[0] == 1 << source
            if t == clock[0]:
                counts["copy_wrong_at_T"] += g % 4 != y[7]
                if "wrong_at_T" not in examples and d[0] == 1 << source:
                    examples["wrong_at_T"] = dict(direct=i, copy=j, t=t, prior_scored=actual[:t - 1],
                                                  forecast=d, duration=x[5], masks=[x[7], y[7]])
    require(counts["same_tracks"] == 1096, "common driver size")
    return dict(counts), examples


def measure():
    out = {}
    for engine in ENGINES:
        prefix = engine[0]
        clear = list(tracks(prefix + "clear"))
        require(len(clear) == 2740, "transfer size")
        pairs, samples = compare_stations(clear)
        copies, example = shadow(clear, tracks(prefix + "copy"))
        shifts = {name: timing(clear, tracks(prefix + name), name) for name in ("names", "late", "gaps", "noise")}
        out[engine] = dict(stations=pairs, copies=copies, examples={**samples, **example}, shifts=shifts)
    return out


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
