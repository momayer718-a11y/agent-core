"""Check the meter census by counting ranks within one colour, not plate queues."""

from collections import Counter, defaultdict
import csv
from io import StringIO
from itertools import product


def colour_summary(layout, word):
    """Return the order's end colour and old-colour movement opportunities."""
    original = layout[0]
    rotations = mandatory = possible = 0
    for step in word:
        if step == "x":
            rotations += layout[0] == original
            layout = layout[1:] + layout[0]
        else:
            possible += layout[0] == layout[1] == original
            mandatory += layout[0] == original and layout[1] != original
            layout = layout[1] + layout[0] + layout[2:]
    return layout[0], rotations, mandatory, possible


def home_pair(layout, word, old_bit):
    """Decode home on feasible readings with exactly two original-colour plates."""
    if (type(layout) is not str or len(layout) != 4 or set(layout) != {"0", "1"}
            or layout.count(layout[0]) != 2 or type(word) is not str or set(word) - set("xy")
            or type(old_bit) is not int or old_bit not in (0, 1)):
        raise ValueError("requires a balanced layout, work order and one bit")
    end, rotations, forced, possible = colour_summary(layout, word)
    if not possible and forced % 2 != old_bit:
        raise ValueError("impossible counter reading")
    return end == layout[0] and (rotations + old_bit - forced) % 2 == 0


def distribution(label, word):
    """Count paths by old plate's rank, original colour wear and other wear.

    An integer mask represents the positions occupied by the original colour.
    Each count also retains the smallest binary path that reached this state.
    """
    m = label.count(label[0])
    mask = sum(1 << i for i, bit in enumerate(label) if bit == label[0])
    states = {(0, 0, 0): (1, "")}
    optional = []
    for t, step in enumerate(word):
        front = mask & 1
        rotate = step == "x"
        choice = not rotate and (mask & 3) in (0, 3)
        if choice:
            optional.append(t)
        after = {}
        for (rank, own, other), (ways, prefix) in states.items():
            for move in ((0, 1) if choice else (1,)):
                r, a, b = rank, own, other
                path = prefix
                if rotate:
                    r = (rank - front) % m
                else:
                    if choice:
                        path += str(move)
                        if move and front and r < 2:
                            r ^= 1
                    a += move * front
                    b += move * (1 - front)
                key = r, a, b
                prior, first = after.get(key, (0, path))
                after[key] = prior + ways, min(first, path)
        states = after
        if rotate:
            mask = (mask >> 1) | (front << 3)
        elif not choice:
            mask ^= 3

    if sum(count for count, _ in states.values()) != 1 << len(optional):
        raise ArithmeticError("lost multiplicity")
    return mask & 1, states, optional


def source_for(word, optional, bits):
    """Follow the final slot backwards for the witness paths only."""
    switch = dict(zip(optional, bits, strict=True))
    index = 0
    for position in range(len(word) - 1, -1, -1):
        if word[position] == "x":
            index = (index + 1) % 4
        elif index < 2 and switch.get(position, "1") == "1":
            index ^= 1
    return index


def audit(rows, examples):
    counts = defaultdict(Counter)
    witnesses = {}
    for n in range(10):
        for marks in product("xy", repeat=n):
            word = "".join(marks)
            for i in range(16):
                label = format(i, "04b")
                m = label.count(label[0])
                same, outcomes, optional = distribution(label, word)
                end = label[0] if same else str(1 - int(label[0]))
                by_view = defaultdict(lambda: defaultdict(dict))
                for (rank, own, other), (ways, path) in outcomes.items():
                    home = bool(same and rank == 0)
                    stayed = "x" not in word and own + other == 0
                    if m == 2 and home != home_pair(label, word, own & 1):
                        raise ArithmeticError("parity prediction contradicted")
                    c0, c1 = (own, other) if label[0] == "0" else (other, own)
                    measures = {"none": "-", "old_bit": str(own & 1),
                                "other_bit": str(other & 1), "total": str(c0 + c1),
                                "split": f"{c0}/{c1}"}
                    for view, value in measures.items():
                        for prop, answer in (("home", home), ("stayed", stayed)):
                            group = by_view[view, prop][value]
                            old, best = group.get(answer, (0, (path, stayed)))
                            group[answer] = old + ways, min(best, (path, stayed))

                for (view, target), groups in by_view.items():
                    key = str(m), view, target
                    stats = counts[key]
                    stats["orders"] += 1
                    stats["groups"] += len(groups)
                    pairs = []
                    for value, group in groups.items():
                        size = sum(v[0] for v in group.values())
                        stats["paths"] += size
                        if len(group) == 1:
                            stats["certain_yes" if True in group else "certain_no"] += size
                        else:
                            stats["ambiguous_groups"] += 1
                            stats["ambiguous_paths"] += size
                            stats["min_wrong_if_forced"] += min(v[0] for v in group.values())
                            first, second = sorted(v[1] for v in group.values())
                            pairs.append((second, first, value))
                    if pairs:
                        stats["ambiguous_orders"] += 1
                        if key not in witnesses:
                            (b, stay_b), (a, stay_a), value = min(pairs)
                            src = [source_for(word, optional, bits) for bits in (a, b)]
                            witnesses[key] = [word, label, end, value, a, b,
                                              *map(str, src), str(int(stay_a)), str(int(stay_b))]

    columns = ("orders", "paths", "groups", "ambiguous_orders", "ambiguous_groups",
               "certain_yes", "certain_no", "ambiguous_paths", "min_wrong_if_forced")
    metrics = list(csv.reader(StringIO(rows)))
    wanted = [[*key, *(str(counts[key][field]) for field in columns)] for key in sorted(counts)]
    if metrics != [["m", "view", "target", *columns], *wanted]:
        raise ArithmeticError("rank census differs")
    pairs = list(csv.reader(StringIO(examples)))
    if pairs[1:] != [[*key, *witnesses[key]] for key in sorted(witnesses)]:
        raise ArithmeticError("first counterexample differs")
    base = [data for (_, view, prop), data in counts.items() if view == "none" and prop == "home"]
    return sum(d["orders"] for d in base), sum(d["paths"] for d in base), len(witnesses)
