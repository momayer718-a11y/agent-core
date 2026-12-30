"""Break down all decisions without removing failures, ties or quiet cases."""

from collections import Counter, defaultdict
from csv import DictReader
from io import StringIO
from pathlib import Path

from run_grid import checked, table


def records(text):
    return list(DictReader(StringIO(text)))


def by_name(outputs, prefix, key):
    return records(outputs[prefix + "_" + key + ".csv"])


def folder(prefix):
    root = Path(__file__).resolve().parent
    return {f.name: f.read_text(encoding="utf-8") for f in root.glob(prefix + "_*.csv")}


def split(c):
    k = int(c["cutoff"])
    if not c["diff"] or int(c["diff"]) > k:
        return "same"
    if not c["visible"] or int(c["visible"]) > k:
        return "unseen"
    return "observed"


def crossed(s, key, c):
    return int(bool(s[key]) and int(s[key]) <= int(c["cutoff"]))


def factors(c):
    yield "all", "*"
    for fact in ("distance", "gap", "wait", "rush", "drive", "neighbor", "lead", "report"):
        yield fact, c[fact]
    yield "split", split(c)
    yield "drive_report", c["drive"] + "." + c["report"]
    yield "neighbor_report", c["neighbor"] + "." + c["report"]


COUNTS = "right wrong abstain fixed_right at_T catch waste miss keep".split()
EXTRAS = ("n any_wrong any_switch any_retract any_right leads ticks "
          "same unseen observed empty both several one physical").split()
KEYS = ["world", "link", "part", "policy", "factor", "level"]


def summary(outputs, prefix):
    cases = by_name(outputs, prefix, "cases")
    scores = by_name(outputs, prefix, "scores")
    groups = defaultdict(Counter)
    for s in scores:
        c = cases[int(s["id"])]
        panel = "error" if c["T"] else "quiet"
        counts = {name: int(s[name]) for name in COUNTS}
        checked(counts["right"] + counts["wrong"] + counts["abstain"] == 1, "trichotomy")
        checked(counts["catch"] + counts["miss"] == int(c["denied"]), "miss totals")
        checked(counts["waste"] + counts["keep"] == int(c["served"]), "kept totals")
        counts.update(n=1, leads=int(bool(s["lead"])), ticks=int(s["lead"] or 0))
        for label in ("wrong", "right", "switch", "retract"):
            field = ("first_" if label in ("wrong", "right") else "") + label
            counts["any_" + label] = crossed(s, field, c)
        if s["policy"] == "exact":
            counts[split(c)] = 1
            counts[c["kind"]] = 1
            counts["physical"] = int(c["identified"])
        for fact, level in factors(c):
            key = (c["world"], c["link"], panel, s["policy"], fact, level)
            groups[key].update(counts)
    cols = COUNTS + EXTRAS
    # Empty fields mark measures specific to the exact rule.
    return table(KEYS + cols,
                 ((*key, *(cnt[k] if key[3] == "exact" or k in cols[:-8] else ""
                           for k in cols)) for key, cnt in sorted(groups.items())))


if __name__ == "__main__":
    print(summary(folder("dev"), "dev"), end="")
