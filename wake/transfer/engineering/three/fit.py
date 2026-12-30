"""Isolated learner. Only ordinary six-tick tapes enter this process."""

import json
import sys


def derive(tapes):
    digits = "0123456789abcdefghijklmnopqrstuv"
    histories = {"": {}}
    for row in tapes:
        s = ""
        for ch in row:
            q, r = divmod(digits.index(ch), 8)
            if histories[s].setdefault(q, r) != r:
                raise ValueError("conflicting primary or gauge")
            s += str(q)
            histories.setdefault(s, {})
    order = sorted(histories, key=lambda s: (len(s), s))
    horizon = max(map(len, order))
    previous = dict.fromkeys(order, 0)
    chosen, selected, report = None, None, []
    for k in range(1, horizon):
        signatures = {}
        label = {}
        for h in order:
            if len(h) <= horizon-k:
                key = tuple((histories[h][q], previous[h+str(q)]) for q in range(4))
                label[h] = signatures.setdefault(key, len(signatures))
        proposals = {}
        examples = {}
        for h in label:
            if len(h) < horizon-k:
                for q in range(4):
                    arc = label[h], q
                    result = (histories[h][q], label[h+str(q)])
                    proposals.setdefault(arc, {}).setdefault(result, h)
                    if len(proposals[arc]) > 1 and arc not in examples:
                        examples[arc] = list(proposals[arc].values())[:2]
        missing = len(signatures)*4-len(proposals)
        collision = ["", "", ""]
        if examples:
            a = min(examples)
            collision = [*(s or "-" for s in examples[a]), a[1]]
        errors = -1
        if not examples and not missing:
            graph = [[list(next(iter(proposals[i, q]))) for q in range(4)]
                     for i in range(len(signatures))]
            errors = 0
            for row in tapes:
                x = 0
                for ch in row:
                    u, actual = divmod(digits.index(ch), 8)
                    expected, x = graph[x][u]
                    errors += expected != actual
            if not errors and chosen is None:
                chosen = graph
                selected = k
        report.append([k, len(label), len(signatures), missing, len(examples), errors, *collision])
        previous = label
    return chosen, selected, report


if __name__ == "__main__":
    print(json.dumps(derive(json.load(sys.stdin)), separators=(",", ":")))
