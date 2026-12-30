"""Exhaust all optional movements, keeping the physical plate identities."""

from collections import defaultdict
from typing import NamedTuple

from press import layouts, table, words


class Path(NamedTuple):
    line: tuple[int, ...]
    stayed: bool
    bits: str
    c0: int
    c1: int


VIEWS = ("none", "other_bit", "old_bit", "total", "split")
TARGETS = ("home", "stayed")


def paths(label, order):
    """Return every realization in lexicographic order of optional choices."""
    active = [Path((0, 1, 2, 3), True, "", 0, 0)]
    for mark in order:
        children = []
        for state in active:
            line, _, bits, c0, c1 = state
            if mark == "x":
                children.append(Path(line[1:] + line[:1], False, bits, c0, c1))
                continue
            colour = label[line[0]]
            if colour == label[line[1]]:
                children.append(state._replace(bits=bits + "0"))
                bits += "1"
            children.append(Path((line[1], line[0], *line[2:]), False, bits,
                                 c0 + (colour == "0"), c1 + (colour == "1")))
        active = children
    return active


def readings(old, path):
    own, other = (path.c0, path.c1) if old == "0" else (path.c1, path.c0)
    return ("-", str(other % 2), str(own % 2), str(own + other), f"{path.c0}/{path.c1}")


def examine():
    # For each order, keep the first path per reading and both answer counts.
    totals = defaultdict(lambda: [0] * 9)
    first_pair = {}
    for order in words(0, 9):
        for label in layouts():
            history = paths(label, order)
            m = label.count(label[0])
            colour = label[history[0].line[0]]
            if len(history) != 2**len(history[0].bits):
                raise ArithmeticError("incomplete choice set")
            buckets = defaultdict(dict)
            for path in history:
                if label[path.line[0]] != colour:
                    raise ArithmeticError("a hidden choice changed a product")
                for view, signal in zip(VIEWS, readings(label[0], path), strict=True):
                    for target, answer in zip(TARGETS, (path.line[0] == 0, path.stayed)):
                        key = m, view, target
                        record = buckets[key].setdefault(signal, [0, 0, path, answer])
                        record[int(answer)] += 1
                        if answer != record[3] and key not in first_pair:
                            former = record[2]
                            first_pair[key] = [
                                order, label, colour, signal, former.bits, path.bits,
                                former.line[0], path.line[0], int(former.stayed), int(path.stayed)
                            ]
            for key, groups in buckets.items():
                row = totals[key]
                row[0] += 1
                row[1] += len(history)
                row[2] += len(groups)
                disputed = 0
                for no, yes, _, _ in groups.values():
                    if no and yes:
                        disputed += 1
                        row[7] += yes + no
                        row[8] += min(yes, no)
                    else:
                        row[5] += yes
                        row[6] += no
                row[3] += disputed > 0
                row[4] += disputed

    metrics = [["m", "view", "target", "orders", "paths", "groups", "ambiguous_orders",
                "ambiguous_groups", "certain_yes", "certain_no", "ambiguous_paths",
                "min_wrong_if_forced"]]
    examples = [["m", "view", "target", "word", "layout", "print", "reading", "bits1",
                 "bits2", "source1", "source2", "stayed1", "stayed2"]]
    for key, row in sorted(totals.items()):
        if row[1] != sum(row[5:8]) or (row[3] > 0) != (key in first_pair):
            raise ArithmeticError("broken accounting")
        metrics.append([*key, *row])
        if key in first_pair:
            examples.append([*key, *first_pair[key]])
    if len(totals) != 40:
        raise ArithmeticError("missing condition")
    return {"meter.csv": table(metrics), "pairs.csv": table(examples)}


if __name__ == "__main__":
    for result in examine().values():
        print(result, end="")
