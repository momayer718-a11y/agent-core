"""New order, new receipt delays, and physically different observational twins."""

import json
import sys

from driver import HERE, collect, old_rules, serialize
from machine import DEVICES, MIXED, charges, delivery, digits, first_error, impact, words
from scoring import choice, table, tally, truth_line

VIEWS = ("nominal", "each", "delay", "odd", "two")
READERS = ("short", "state")
STOCKS = (7, 9)
TWINS = ("gate", "spare", "bypass")


def setups():
    return words([MIXED, "07", "07", MIXED, MIXED])


def physical_twins(row):
    d, s, route = row["device"], row["work"], row["route"]
    result = dict(device=d, work=s, route=route, billed=row["billed"], single=row["impact"])
    for architecture in TWINS:
        delivered = delivery(s, route, architecture)
        if delivery(s, route, "single") != delivered or digits(charges(d, delivered)) != row["billed"]:
            raise ValueError("the twins have different unmodified deliveries")
        result[architecture] = impact(d, s, route, architecture)
    return result


def extract_witnesses(row, selected):
    raw = row["state_each"]
    when, which = choice(raw, row["renamed"])
    t = row["T9"]
    before = when is not None and t and when < t
    short, _ = choice(row["short_each"], row["renamed"])
    if before and (short is None or short >= t):
        selected.setdefault("new_early", row)
    if before and which == truth_line(row["impact"]):
        selected.setdefault("same_appearance", row)
        for view in ("delay", "odd", "two"):
            other, _ = choice(row["state_"+view], row["renamed"])
            if other is None or other >= t:
                selected.setdefault("lost_"+view, row)
    if row["bill_split"] and row["seen_two"] == 0:
        selected.setdefault("grouped_silence", row)
    if row["word_split"] and not row["bill_split"] and t:
        selected.setdefault("invisible", row)


def run(folder=HERE):
    short = old_rules()
    learned = json.loads((HERE / "states.json").read_text())
    single, synced, impacts, examples = [], [], {}, {}
    for device in DEVICES:
        models = {"short": short[device], "state": learned[device]}
        for sync, target in ((False, single), (True, synced)):
            data = collect(device, setups(), models, VIEWS, sync=sync, folder=folder)
            for row in data:
                for cap in STOCKS:
                    row[f"T{cap}"] = first_error(row["work"], map(int, row["billed"]),
                                                 cap, short[device])
                if not sync:
                    key = device, row["work"], row["route"]
                    if key not in impacts:
                        impacts[key] = physical_twins(row)
                    extract_witnesses(row, examples)
                target.append(row)

    summary = {}

    def append(layout, counts):
        for key, values in counts.items():
            summary[(layout, *key)] = values

    append("single", tally(single, short, STOCKS, READERS, VIEWS))
    append("sync", tally(synced, short, STOCKS, READERS, ("each",)))
    for name in TWINS:
        matched = (dict(row, impact=impacts[row["device"], row["work"], row["route"]][name])
                   for row in single)
        append(name, tally(matched, short, STOCKS, ("state",), ("each",), benchmarks=False))
    return {"test_log.csv": serialize(single+synced), "causes.csv": serialize(list(impacts.values())),
            "held.csv": table(summary, "layout device stock rule view method"),
            "evidence.json": json.dumps(examples, sort_keys=True, indent=2) + "\n"}


if __name__ == "__main__":
    sys.stdout.write(run()[sys.argv[1]])
