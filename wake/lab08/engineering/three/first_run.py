"""Replay the first preregistered batch from the frozen archive rules."""

import json

from grade import grade, twins
from trial import NAMES, ROOT, ledger_text, records


def rebuild():
    rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
    traces, seals = records(rules)
    if set(traces) != {"wheel", "pan"} or any(len(items) != 21870 for items in traces.values()):
        raise ArithmeticError("unexpected sample count")
    outputs = {world + ".csv": ledger_text(items) for world, items in traces.items()}
    outputs["seals.csv"] = seals
    outputs["scores.csv"] = grade(traces, NAMES)
    outputs["paired.csv"] = twins(traces)
    return outputs


if __name__ == "__main__":
    for name, content in rebuild().items():
        if name in ("scores.csv", "paired.csv"):
            print(content, end="")
