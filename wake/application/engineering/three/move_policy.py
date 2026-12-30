"""Commit scope rules for a single position before any new batch is shown."""

import itertools
from pathlib import Path
from tempfile import TemporaryDirectory

from policy import digest, encode
from workshop import KINDS, work

PORTS = "JKL"
MODES = ("all", "delay_both", "delay_gone", "delay_live")
RULES = ("covered", "fixed", "gate", "live", "strict", "switch")
ARMS = tuple(a + "." + b for a in MODES for b in RULES)


def project(rule, visible):
    """No delivery-mode label or hidden cut enters a decision table key."""
    fields = {
        "fixed": (),
        "live": ("starts", "exited"),
        "switch": ("starts", "exited", "arrived"),
        "covered": ("starts", "exited", "arrived", "sent_live"),
        "gate": ("starts", "exited", "closed"),
        "strict": ("starts", "exited", "closed", "arrived"),
    }
    return {key: visible[key] for key in fields[rule]}


def _choose(rule, row):
    if rule == "fixed":
        return PORTS[0]
    gone = row["exited"][0]
    live, = [p for p in row["starts"] if p != gone]
    if rule == "live":
        return live
    if rule == "gate":
        move = row["closed"]
    elif rule == "strict":
        move = row["closed"] and gone in row["arrived"]
    else:
        move = gone in row["arrived"] and live not in row["arrived"]
        if rule == "covered":
            move = move and row["sent_live"] == row["arrived"].count(live)
    return gone if move else live


def calibration():
    rows = []
    for kind in KINDS:
        with TemporaryDirectory() as base:
            for _ in range(3):
                for p in PORTS:
                    rows.append([p, work(Path(base), kind, p)])
    old = {}
    for p in PORTS:
        answers = {a for q, a in rows if q == p}
        if answers != {"ready"}:
            raise RuntimeError("unexpected old work")
        old[p] = answers.pop()
    tables = {rule: {} for rule in RULES}
    for live, gone in itertools.permutations(PORTS, 2):
        for closed, sent, seen_live, seen_gone in itertools.product((False, True), repeat=4):
            if (closed and sent) or (seen_live and not sent):
                continue
            arrived = sorted([live] * seen_live + [gone] * seen_gone)
            signals = {"starts": sorted([live, gone]), "exited": [gone], "closed": closed,
                       "sent_live": int(sent), "arrived": arrived}
            for rule in RULES:
                projected = project(rule, signals)
                tables[rule][encode(projected)] = _choose(rule, projected)
    return {"old_rows": rows, "old": old, "version": digest(old), "tables": tables}


def bind(packet, views):
    targets = {}
    for arm in ARMS:
        mode, rule = arm.split(".")
        key = encode(project(rule, views[mode]))
        targets[arm] = packet["tables"][rule][key]
    return {"version": packet["version"], "views": views, "targets": targets}


def issue(packet, bound, query, tick):
    rows = []
    for arm in ARMS:
        mode, rule = arm.split(".")
        seen = project(rule, bound["views"][mode])
        rows.append({"op": "predict", "id": arm + "." + str(tick), "tick": tick,
                     "query": query, "version": bound["version"], "input": digest([seen, query]),
                     "proposal": packet["old"][query], "hold": bound["targets"][arm] == query})
    return rows
