"""Construct paired physical and observation controls, never score online."""

from collections import defaultdict
from dataclasses import asdict
from record import account_table, assess, bills, row, table
from press import development, simulate
from rule import decide


def replay(pair, policy):
    worlds = [{"usual": simulate(pair, j, policy)} for j in (0, 1)]
    for j, bundle in enumerate(worlds):
        for arm in ("now", "keep", "quit", "plain", "hide", "message", "cool", "body", "other"):
            bundle[arm] = simulate(pair, j, policy, arm, worlds[1-j]["usual"])
        original = bundle["usual"]
        e = pair.event
        for arm in ("keep", "quit", "hide", "message", "cool", "body", "other"):
            prior = e+1 if arm in ("cool", "body", "other") else e+2
            run = bundle[arm]
            if original.a[:prior] != run.a[:prior] or original.b[:prior] != run.b[:prior]:
                raise ArithmeticError("pre-intervention physical change")
        for arm in ("cool", "body", "other"):
            if any(getattr(original, p)[e+1][:3] != getattr(bundle[arm], p)[e+1][:3]
                   for p in "ab"):
                raise ArithmeticError("unannounced mark changed an intention")
    return worlds


def produce(label, scenarios, expected, policy=decide):
    data, ledger = defaultdict(list), {}
    for pair in scenarios:
        data["settings"].append(asdict(pair))
        worlds = replay(pair, policy)
        data["pairs"].append(assess(pair, worlds))
        for j, current in enumerate(worlds):
            for arm, actual in current.items():
                data[arm].append(row(pair, j, actual, current["keep"]))
            bills(ledger, pair, j, current)
    if len(data["settings"]) != expected:
        raise ArithmeticError("incomplete calendar")
    packed = {label + "_" + key + ".csv": table(lines) for key, lines in data.items()}
    packed[label + "_bills.csv"] = account_table(ledger)
    return packed


def develop():
    return produce("dev", development(), 1152)
