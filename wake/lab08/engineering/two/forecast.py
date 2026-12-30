"""Predict from frozen tables and new orders. Read one JSON value on stdin."""

import json
import sys


def check_table(table):
    if type(table) is not dict or table.keys() != {"nodes", "start"}:
        raise ValueError("missing or unresolved table")
    nodes = table["nodes"]
    if type(nodes) is not list or not nodes:
        raise ValueError("expected states")
    start = table["start"]
    if type(start) is not int or not 0 <= start < len(nodes):
        raise ValueError("unknown start")
    for row in nodes:
        if (type(row) is not list or len(row) != 3 or any(type(n) is not int for n in row)
                or row[0] not in (0, 1) or any(not 0 <= n < len(nodes) for n in row[1:])):
            raise ValueError("invalid transition")


def trace(tables, keys, order, layouts):
    # The transfer assumption is that each order selects the same source
    # position across layouts. Retain all consistent columns, even on ties.
    states = [tables[key]["start"] for key in keys]
    stayed = True
    for mark in ("", *order):
        if mark:
            column = 1 if mark == "x" else 2
            states = [tables[key]["nodes"][i][column] for key, i in zip(keys, states)]
        bits = [str(tables[key]["nodes"][i][0]) for key, i in zip(keys, states)]
        possible = [j for j in range(4) if all(key[j] == bit for key, bit in zip(keys, bits))]
        if not possible:
            return {"sources": [], "prints": "?" * len(layouts), "stayed": None}
        if 0 not in possible:
            stayed = False
        elif len(possible) > 1 and stayed:
            stayed = None

    def imprint(layout):
        options = {layout[j] for j in possible}
        return next(iter(options)) if len(options) == 1 else "?"

    return {"sources": possible, "prints": "".join(map(imprint, layouts)), "stayed": stayed}


def predict(rules, layouts, words):
    main = ("0011", "0101")
    if type(rules) is not dict or rules.keys() != {*main, "1100"}:
        raise ValueError("expected the three frozen tables")
    for table in rules.values():
        check_table(table)
    if type(layouts) is not list or not layouts or any(
        type(s) is not str or len(s) != 4 or set(s) - set("01") for s in layouts
    ):
        raise ValueError("bad layouts")
    if type(words) is not list or any(type(w) is not str or set(w) - set("xy") for w in words):
        raise ValueError("bad orders")
    return [{
        "paired": trace(rules, main, w, layouts),
        "single": trace(rules, ("0011",), w, layouts),
        "complement": trace(rules, ("0011", "1100"), w, layouts),
        "sorted": trace(rules, main, "".join(sorted(w)), layouts),
    } for w in words]


if __name__ == "__main__":
    request = json.load(sys.stdin)
    json.dump(predict(request["rules"], request["layouts"], request["words"]),
              sys.stdout, separators=(",", ":"))
    print()
