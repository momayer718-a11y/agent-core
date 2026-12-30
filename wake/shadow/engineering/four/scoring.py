"""Frozen evaluation. Only the scoring side sees inventory and interventions."""

from collections import Counter, defaultdict
from functools import lru_cache
import json
import sys

from driver import HERE, collect, old_rules, serialize
from machine import DEVICES, MIXED, NAMES, csv_text, first_error, words

MEASURES = (
    "runs clean t_runs choices pending conflict withdrawn wrong inactive joint "
    "early_ok early_wrong missed late clean_called false_stop lead "
    "no_word_split same_bill not_seen still_open wrong_choice"
).split()
BASELINES = ("last", "busy", "name", "first_last", "first_busy")


def truth_line(mask):
    return {"101": 0, "011": 1}.get(mask)


def choice(path, renamed):
    for k, state in enumerate(path):
        if state in "ab":
            return k, "ab".index(state) ^ renamed
    return None, None


@lru_cache(maxsize=65536)
def activity(s, renamed, side, k):
    """3 operations per batch per line. A side job follows the last operation."""
    names = NAMES[renamed]
    latest = [0, 0]
    count = [0, 0]
    for t, w in enumerate(s[:k], 1):
        for i in range(2):
            extra = int(side and int(w)//4 == i)
            latest[i] = 2*t + extra
            count[i] += 3 + extra
    def pick(items):
        return min(range(2), key=lambda i: (-items[i], names[i]))
    return pick(latest), pick(count), pick((0, 0))


def controls(row, k, side):
    s, renamed = row["work"], row["renamed"]
    last, busy, name = activity(s, renamed, side, k) if k else (None,)*3
    any_last, any_busy, _ = activity(s, renamed, side, 1)
    return ((k, last), (k, busy), (k, name), (1, any_last), (1, any_busy))


def before(event, t):
    return 0 < event < t


def mark(count, row, t, seen, mask, k, selected, path):
    count["runs"] += 1
    count["clean" if not t else "t_runs"] += 1
    if "x" in path:
        count["conflict"] += 1
        count["withdrawn"] += k is not None
    acted = k is not None
    if not acted and "x" not in path:
        count["pending"] += 1
    if acted:
        correct = selected == truth_line(mask)
        count["choices"] += 1
        count["wrong"] += not correct
        count["inactive"] += mask[selected] == "0"
        count["joint"] += mask == "111"
        if not t:
            count["clean_called"] += 1
            count["false_stop"] += k < len(row["work"])
        elif k >= t:
            count["late"] += 1
        elif correct:
            count["early_ok"] += 1
            count["lead"] += t-k
            return
        else:
            count["early_wrong"] += 1
            count["false_stop"] += 1
    if t:
        count["missed"] += 1
        if acted and k < t:
            count["wrong_choice"] += 1
        elif not before(row["word_split"], t):
            count["no_word_split"] += 1
        elif not before(row["bill_split"], t):
            count["same_bill"] += 1
        elif not before(seen, t):
            count["not_seen"] += 1
        else:
            count["still_open"] += 1


def tally(rows, rules, stocks, readers, views, benchmarks=True):
    counts = defaultdict(Counter)
    for row in rows:
        device, work, mask = row["device"], row["work"], row["impact"]
        for stock in stocks:
            t = first_error(work, map(int, row["billed"]), stock, rules[device])
            for reader in readers:
                for view in views:
                    key = device, stock, reader, view
                    path = row[reader+"_"+view]
                    k, selected = choice(path, row["renamed"])
                    seen = row["seen_"+view]
                    for side in (False, True):
                        mark(counts[key+("reader",)], row, t, seen, mask, k, selected, path)
                        if benchmarks:
                            for label, (when, who) in zip(BASELINES, controls(row, k, side), strict=True):
                                mark(counts[key+(label,)], row, t, seen, mask, when, who, "")
    return counts


def table(counts, key_fields="device stock rule view method"):
    for v in counts.values():
        if v["t_runs"] != v["missed"] + v["early_ok"]:
            raise ValueError("unaccounted runs")
    return csv_text(key_fields+" "+" ".join(MEASURES),
                    ((*key, *(v[k] for k in MEASURES)) for key, v in sorted(counts.items())))


def develop(folder=HERE):
    rules = old_rules()
    all_rows = []
    views = ("nominal", "each")
    for device in DEVICES:
        records = collect(device, words([MIXED]*4), {"short": rules[device]}, views, folder=folder)
        for row in records:
            row["T7"] = first_error(row["work"], map(int, row["billed"]), 7, rules[device])
        all_rows.extend(records)
    counts = tally(all_rows, rules, [7], ["short"], views)
    examples = {}
    for row in all_rows:
        device, t = row["device"], row["T7"]
        k, who = choice(row["short_each"], row["renamed"])
        if t and k is not None and k < t and who == truth_line(row["impact"]):
            examples.setdefault(device+"_early", row)
        if row["word_split"] and not row["bill_split"] and t:
            examples.setdefault(device+"_hidden", row)
        if not t and k is not None:
            examples.setdefault(device+"_clean_call", row)
    return {"dev_log.csv": serialize(all_rows), "dev_summary.csv": table(counts),
            "dev_examples.json": json.dumps(examples, indent=2, sort_keys=True) + "\n"}


if __name__ == "__main__":
    sys.stdout.write(develop()[sys.argv[1]])
