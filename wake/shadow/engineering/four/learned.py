"""Infer transitions solely from old triples, without observing a machine state."""

from collections import defaultdict
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def infer(records):
    observations = defaultdict(lambda: defaultdict(set))
    labels = defaultdict(set)
    for s, costs, marks in records:
        for k, w in enumerate(s):
            observations[s[:k]][w].add(int(costs[k]))
            labels[w].add(marks[k])
    alphabet = sorted(labels)
    if any(len(group) != 1 for group in labels.values()):
        raise ValueError("old label conflict")
    signatures = {}
    for prefix, row in observations.items():
        if sorted(row) != alphabet or any(len(v) != 1 for v in row.values()):
            raise ValueError("incomplete or conflicting continuation")
        signatures[prefix] = tuple(next(iter(row[w])) for w in alphabet)
    ids = {v: str(i) for i, v in enumerate(sorted(set(signatures.values())))}
    group = {prefix: ids[signature] for prefix, signature in signatures.items()}
    transitions = {}
    for prefix in sorted(group, key=lambda u: (len(u), u)):
        if all(prefix+w in group for w in alphabet):
            state = group[prefix]
            row = {w: [[fee], group[prefix+w]]
                   for w, fee in zip(alphabet, signatures[prefix], strict=True)}
            if transitions.setdefault(state, row) != row:
                raise ValueError("same signature has distinct observed successors")
    if set(transitions) != set(group.values()):
        raise ValueError("no complete representative for a signature")
    for s, costs, _ in records:
        state = group[""]
        for k, w in enumerate(s):
            if state != group[s[:k]]:
                raise ValueError("inconsistent prefix merge")
            choices, state = transitions[state][w]
            if choices != [int(costs[k])]:
                raise ValueError("training replay")
    return {"start": group[""], "old": {k: next(iter(v)) for k, v in labels.items()},
            "table": transitions}


def learn():
    histories = defaultdict(list)
    with (HERE / "old.csv").open() as f:
        for row in csv.DictReader(f):
            histories[row["device"]].append((row["work"], row["charges"], row["labels"]))
    return {k: infer(rows) for k, rows in histories.items()}


def frozen():
    return json.dumps(learn(), sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    print(frozen(), end="")
