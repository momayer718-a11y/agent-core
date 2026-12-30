"""Fit lagged flow thresholds from request and receipt tapes alone."""

import json
import sys


def fit(tapes):
    # At a prefix of length t, collect five lagged counts for each flow.
    # Requested port returns one exactly on the low side of its signed feature.
    hist = [[0] * 4 for _ in range(4)]
    bins = {(bit, a, d): ([], []) for bit in (2, 1) for a in range(5) for d in range(5)}
    for inputs, replies in tapes:
        accepted = [0] * 5
        delivered = [0] * 5
        for u, y in zip(map(int, inputs), map(int, replies), strict=True):
            hist[u][y] += 1
            for bit, sign in ((2, 1), (1, -1)):
                if u & bit:
                    flag = int(bool(y & bit))
                    for a, incoming in enumerate(reversed(accepted)):
                        for d, outgoing in enumerate(reversed(delivered)):
                            bins[bit, a, d][flag].append(sign * (incoming - outgoing))
            accepted = accepted[1:] + [accepted[-1] + (y >> 1)]
            delivered = delivered[1:] + [delivered[-1] + (y & 1)]
    rules = {"in": [], "out": [], "common": "", "majority": ""}
    for row in hist:
        most = row.index(max(row))
        rules["majority"] += str(most)
        rules["common"] += str(most) if row[most] == sum(row) else "?"
    grid = []
    for (bit, a, d), (no, yes) in bins.items():
        name = "in" if bit == 2 else "out"
        if not yes or not no:
            raise ValueError("both outcomes required by this training design")
        lo, hi = max(yes), min(no)
        grid.append([name, a, d, len(yes), len(no), lo, hi, int(lo < hi)])
        if lo < hi:
            rules[name].append([a, d, lo, hi])
    return rules, grid, hist


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(fit(json.loads(line))), flush=True)
