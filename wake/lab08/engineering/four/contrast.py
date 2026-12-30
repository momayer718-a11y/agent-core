"""Paired comparison of the two model families on the second calendar."""

from collections import Counter, defaultdict
import json

from pairs import load_run
from run_grid import checked, table


KEY = ("world link part wait drive report relation second reader").split()
TOTAL = ("n right wrong abstain fixed_right one_clock target_clock one_law target_law "
         "identified lost at_T catch waste miss keep").split()


def relation(c):
    first = c["neighbor"].split(".")[0]
    if first == "sync":
        return first
    short = int(c["distance"]) in (4, 5)
    return "opposed" if short == (first == "late") else "other"


def cells(outputs):
    grouped = defaultdict(Counter)
    arms = {}
    for label in ("ticks", "joint"):
        cases, scores, _, logs = load_run(outputs, label)
        arms[label] = cases
        rules = json.loads(outputs[label + "_book.json"])["rules"]
        for i, c in enumerate(cases):
            s = scores[i, "exact"]
            second = c["neighbor"].split(".")[1]
            key = (c["world"], c["link"], "error" if c["T"] else "quiet",
                   c["wait"], c["drive"], c["report"], relation(c), second, label)
            clock = "t" if c["world"] == "belt" else "m"
            law = clock + c["distance"]
            a, b = (int(x) for x in c["pivot"].split(".")[1:3])
            present = [r for j, r in enumerate(rules) if (a | b) >> j & 1]
            modes = {r[0] for r in present}
            # Score the mechanical law even when the two names are tied.
            # On bypass runs this is the law of the hidden output stream.
            row = {name: int(s[name]) for name in
                   ("right", "wrong", "abstain", "fixed_right", "at_T", "catch",
                    "waste", "miss", "keep")}
            row.update(n=1, one_clock=int(len(modes) == 1), target_clock=int(modes == {clock}),
                       one_law=int(len(present) == 1), target_law=int(present == [law]),
                       identified=int(c["identified"]))
            # Does even the matched line in the mechanical copy lose its law?
            pos = 1 if c["lead"] == "a" else 2
            bit = (1 << rules.index(law)) if law in rules else 0
            row["lost"] = int(any(not (int(note.split(".")[pos]) & bit)
                                  for note in logs[int(c["tape"])]))
            grouped[key].update(row)
    stable = ("id world distance gap wait rush drive neighbor lead link report test "
              "effect flow T cutoff diff visible missing pending served denied").split()
    checked(len(arms["ticks"]) == len(arms["joint"]), "size mismatch")
    for a, b in zip(arms["ticks"], arms["joint"]):
        checked(all(a[k] == b[k] for k in stable), "comparison changed work")
    return table(KEY + TOTAL, ((*k, *(v[name] for name in TOTAL))
                               for k, v in sorted(grouped.items())))
