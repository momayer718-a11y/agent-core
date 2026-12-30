"""Cross-tabulate the short window, preperiod and recurrent cost signs."""

from collections import Counter, defaultdict
import csv
from io import StringIO

from crossings import PARTIES, START, TIME
from measure import encode, flags_line
from second import ledger


def extended(source):
    return (row for name in sorted(source) if name.startswith("free_")
            for row in csv.DictReader(StringIO(source[name].decode("ascii"))))


def review(source):
    total = defaultdict(Counter)
    examples = {}
    counts = defaultdict(Counter)
    for (case, x, k, l), y in zip(ledger(source), extended(source), strict=True):
        if list(map(str, case)) != list(y.values())[:5]:
            raise ValueError("mismatched continuation")
        tag = "_".join(map(str, case))
        nominal = bytes.fromhex(x["R"])
        fin = int(x["net"])
        mid = sum(int(y["pre_"+p]) for p in PARTIES)
        last = sum(int(y["cycle_"+p]) for p in PARTIES)
        constant = len(set(case.b)) == 1
        clear = set(case.b) == {"1"}
        clean = all(int(x[p+"_slower"]) == 0 for p in PARTIES)
        early_clean = all(all(v <= u for v, u in zip(TIME[f], TIME[g]))
                          for f, g in zip(k[START:], nominal[START:]))
        summary = dict(n=1, shorter=fin < 0, longer=fin > 0, no_slow_job=clean,
                       lead_clean=early_clean, both_clean=clean and early_clean,
                       period_up=last > 0, period_down=last < 0, period_equal=last == 0,
                       short_win_long_loss=fin < 0 < last,
                       short_loss_long_win=last < 0 < fin,
                       prefix_win_long_loss=mid < 0 < last,
                       clean_loss=clean and last > 0,
                       clean_win=clean and last < 0,
                       clean_both_loss=clean and early_clean and last > 0,
                       downstream_only=int(y["after_A"]) >= 0 and last > 0,
                       c_clear_de_loss=not int(y["actions"]) & 4 and last > 0)
        labels = ["all", x["status"]]
        labels.extend(t for t in ("act", "miss", "valid") if x[t] == "1")
        if x["valid"] == "1":
            labels.append("valid_constant" if constant else "valid_mixed")
            if clear:
                labels.append("valid_clear")
            if clean:
                labels.append("valid_clean")
            # The predecision A signal on valid releases depends only on h.
            if last:
                counts[case.h][int(last > 0)] += 1
        for scope in labels:
            total[scope].update(summary)
        if x["valid"] == "1":
            for test in ("period_up", "period_down", "short_win_long_loss",
                         "clean_loss", "clean_win", "clean_both_loss"):
                if summary[test] and test not in examples:
                    examples[test] = [tag, fin, mid, last, int(y["period"])]
    names = ["period_up", "period_down", "short_win_long_loss", "clean_loss",
             "clean_win", "clean_both_loss"]
    class_rows = [["h", "release", "keep", "minimum"]]
    for h in sorted(counts):
        a, b = counts[h][0], counts[h][1]
        class_rows.append([h, a, b, min(a, b)])
    return {"horizons.csv": flags_line(total),
            "witnesses.csv": encode([["condition", "key", "window", "pre", "cycle", "period"],
                                     *([t, *examples.get(t, [""]*5)] for t in names)]),
            "longviews.csv": encode(class_rows)}
