"""Inspect one registered short schedule or another synthetic interval string."""

import argparse
import json

from interleave import ALL, WARM, WIRES, join, service, trace


def replay(wire, word, policy="consensus", turn=None):
    wiring = tuple(map(int, wire))
    tail = tuple(map(int, word))
    if wiring not in WIRES or not tail or set(tail)-set(wiring) or policy not in ALL:
        raise ValueError("use one wiring and a nonempty string of intervals")
    rows = trace(wiring, tail)
    gaps = WARM + tail
    b = [t["b"] for t in rows]
    a = [t[policy] for t in rows]
    actual = service(gaps, a, b)
    old = [t["keep"] for t in rows]
    if turn is not None:
        if not 1 <= turn <= len(tail):
            raise ValueError("one-based item after the opening")
        j = len(WARM) + turn - 1
        if a[j] == old[j]:
            raise ValueError("no deviation on this item")
        other = a.copy()
        other[j] = old[j]
    else:
        other = old
    counter = service(gaps, other, b)
    fields = ("local_A", "local_B", "A", "B", "C", "end")
    for j, row in enumerate(rows):
        row["tail_number"] = max(0, j + 1 - len(WARM))
        row["ledger"] = actual[j]
        row["control"] = counter[j]
        row["delta"] = {k: actual[j][k] - counter[j][k] for k in fields}
    return dict(wire=wire, word=word, policy=policy, revert=turn, items=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wire")
    parser.add_argument("word")
    parser.add_argument("--policy", choices=ALL, default="consensus")
    parser.add_argument("--revert", type=int)
    args = parser.parse_args()
    print(json.dumps(replay(args.wire, args.word, args.policy, args.revert), indent=2))
