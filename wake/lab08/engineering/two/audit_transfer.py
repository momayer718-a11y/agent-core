"""Check the learned tables and outcomes without calling the press or predictor."""

from collections import Counter, defaultdict
from functools import cache
import csv
from io import StringIO
import json


TRAINING = ("0011", "0101", "1100")
HELD = tuple(format(i, "04b") for i in range(16) if format(i, "04b") not in TRAINING)


def read(data, name):
    return list(csv.reader(StringIO(data[name])))[1:]


def orders(first, last):
    # The binary expansion after the leading one indexes the binary word tree.
    digits = str.maketrans("01", "xy")
    for n in range(1 << first, 1 << (last + 1)):
        yield format(n, "b")[1:].translate(digits)


@cache
def origin(word):
    """Follow the final slot backwards in the always-exchange device."""
    position = 0
    for mark in reversed(word):
        if mark == "x":
            position = (position + 1) % 4
        elif position < 2:
            position ^= 1
    return position


def certify_rules(data):
    rows = [[s, w, s[origin(w)]] for s in TRAINING for w in orders(0, 8)]
    if rows != read(data, "archive.csv"):
        raise ArithmeticError("bad development product")
    tables = json.loads(data["rules.json"])
    if set(tables) != set(TRAINING):
        raise ArithmeticError("unexpected training set")
    expected = {format(k, "04b") for k in range(16) if k.bit_count() == 2}
    for label, machine in tables.items():
        nodes = machine["nodes"]
        # Decode each row via its next four imprints under successive x moves.
        colours = []
        for index in range(len(nodes)):
            sequence = ""
            for _ in range(4):
                bit, index, _ = nodes[index]
                sequence += str(bit)
            colours.append(sequence)
        if len(nodes) != 6 or set(colours) != expected or colours[machine["start"]] != label:
            raise ArithmeticError("incomplete row correspondence")
        for seq, (bit, x, y) in zip(colours, nodes, strict=True):
            if (str(bit) != seq[0] or colours[x] != seq[1:] + seq[0]
                    or colours[y] != seq[1] + seq[0] + seq[2:]):
                raise ArithmeticError("unfaithful transition")
    return len(rows), len(tables) * 6


def prints(index):
    return "".join(s[index] for s in HELD)


def expected_choice(word):
    source = origin(word)
    grouped = origin("".join(sorted(word)))
    lo = source - source % 2
    tied = "".join(s[lo] if s[lo] == s[lo + 1] else "?" for s in HELD)
    always_left_pair = all(origin(word[:j]) < 2 for j in range(1, len(word) + 1))
    one = [f"{lo}/{lo + 1}", tied, "?" if always_left_pair else "0"]
    return [word, str(source), prints(source), "0", *one, *one, str(grouped), prints(grouped), "0"]


def check_products(data, forecasts):
    counts = Counter()
    partitions = defaultdict(Counter)
    inverse = str.maketrans("xy", "yx")
    for word, row in zip(orders(9, 12), forecasts, strict=True):
        if row != expected_choice(word):
            raise ArithmeticError("unexpected forecast")
        length = len(word)
        for world, slot in (("normal", origin(word)), ("renamed", origin(word.translate(inverse)))):
            for j, pattern in enumerate(HELD):
                truth = pattern[slot]
                for method, responses in (("paired", row[2]), ("single", row[5]),
                                          ("complement", row[8]), ("sorted", row[11])):
                    value = responses[j]
                    col = 2 if value == "?" else 0 if value == truth else 1
                    counts[world, length, method, col] += 1
                counts[world, length, "known", 0] += 1
                freq = word.count("x")
                for method, info in (("head", ()), ("counts", (freq,)),
                                     ("counts_last", (freq, word[-1]))):
                    partitions[world, length, method, pattern, info][truth] += 1
    for (world, length, method, _, _), pair in partitions.items():
        low, high = sorted([pair["0"], pair["1"]])
        counts[world, length, method, 0] += high
        counts[world, length, method, 1] += low
    for (world, length, method, which), count in list(counts.items()):
        counts[world, 0, method, which] += count
    keys = sorted({k[:3] for k in counts})
    rows = [[world, str(length or "all"), method,
             *(str(counts[world, length, method, i]) for i in range(3))]
            for world, length, method in keys]
    if len(rows) != 80 or rows != read(data, "products.csv"):
        raise ArithmeticError("product score differs")


def check_identity(data):
    groups = Counter()
    witnesses = {}
    scores = defaultdict(Counter)
    for word in orders(9, 12):
        a = origin(word)
        rotations = [origin(word[:t]) for t, m in enumerate(word) if m == "x"]
        for pattern in HELD:
            end = pattern[a]
            same = pattern[0] == end
            # In the skipping device, the only operation changing the order
            # within a colour is a rotation taking its first member to last.
            candidates = [j for j, bit in enumerate(pattern) if bit == end]
            advances = sum(pattern[j] == end for j in rotations)
            b = candidates[advances % len(candidates)]
            stay_b = not rotations and pattern[0] == pattern[1]
            group = (pattern.count(pattern[0]), same, a != b, a == 0, b == 0, False, stay_b)
            groups[group] += 1
            witnesses.setdefault(group, [word, pattern])
            for target, left, right in (("home", a == 0, b == 0), ("stayed", False, stay_b)):
                both = left if left == right else None
                for device, truth in (("A", left), ("B", right)):
                    for method, guess in (("paired", left), ("same_print", same),
                                          ("unanimous", both), ("known", truth)):
                        scores[device, target, method][guess, truth] += 1
    rows = [[*(str(int(x)) for x in key), str(groups[key]), *witnesses[key]]
            for key in sorted(groups)]
    if rows != read(data, "twins.csv"):
        raise ArithmeticError("twin occupancy differs")
    rows = [[*key, *(str(counter[p, v]) for p in (True, False, None) for v in (True, False))]
            for key, counter in sorted(scores.items())]
    if len(rows) != 16 or rows != read(data, "identity.csv"):
        raise ArithmeticError("identity scoring differs")
    return (sum(groups.values()), sum(n for k, n in groups.items() if k[3] != k[4]),
            sum(n for k, n in groups.items() if k[5] != k[6]))


def audit(data):
    training, states = certify_rules(data)
    check_products(data, read(data, "choices.csv"))
    return training, states, *check_identity(data)
