"""Check the boundaries bottom-up on observation trees.

The single-outlet audit uses interval intersections for occupancy and a
minimum over possible clipping positions for the one-bit inventory estimate.
"""

from collections import Counter

from audit_plant import equal, records


class Node:
    def __init__(self, depth=0):
        self.depth = depth
        self.children = {}
        self.events = {}

    def advance(self, event):
        if event not in self.children:
            self.children[event] = Node(self.depth + 1)
        return self.children[event]

    def add(self, outlet, wrong, code):
        if outlet not in self.events:
            self.events[outlet] = [[], []]
        self.events[outlet][int(wrong)].append(code)

    def accumulate(self, counts, witnesses):
        # To mark a port a tick earlier we need only its immediate children.
        child_risk = set()
        for node in self.children.values():
            child_risk.update(node.accumulate(counts, witnesses))
        current = set()
        for port, (good, bad) in self.events.items():
            counts["correct"] += len(good)
            counts["first"] += len(bad)
            if bad:
                current.add(port)
                counts["forced_cells"] += 1
                counts["min_cost"] += len(good)
                if not self.depth:
                    counts["impossible"] += len(bad)
                if good:
                    witnesses.append((self.depth, min(good), min(bad)))
                    counts["mixed_cells"] += 1
                    counts["mixed_first"] += len(bad)
            if bad or port in child_risk:
                counts["min_cost_one"] += len(good)
        return current


def inspect(tree, world, sensor, cases, excluded):
    counts = Counter()
    pairs = []
    tree.accumulate(counts, pairs)
    counts["opportunities"] = counts["first"] + counts["correct"]
    depth, good, bad = min(pairs) if pairs else ("-", "-", "-")
    expected = dict(world=world, sensor=sensor, cases=str(cases), prior_error=str(excluded),
                    prior_ticks=str(depth), good=good, bad=bad)
    for field in ("opportunities correct first forced_cells mixed_cells mixed_first "
                  "min_cost impossible min_cost_one").split():
        expected[field] = str(counts[field])
    if counts["impossible"]:
        expected["min_cost_one"] = "-"
    return expected


def compare(predicted, wrong, errors):
    for method, held in predicted.items():
        errors[method, "missed"] += int(wrong and not held)
        errors[method, "cost"] += int(not wrong and bool(held))


def deployments(world, sensor):
    tree = Node()
    n = 0
    errors = Counter()
    files = [records("hold_" + suffix) for suffix in ("seen", "at", "added")]
    for seen, at, masks in zip(*files, strict=True):
        if world == "orders" and seen["change"] == "swap":
            continue
        n += 1
        node = tree
        events = zip(at["requests"], at["old"], seen["visible"], seen["clear"], seen["motion"],
                     strict=True)
        for t, (port, old, color, empty, motion) in enumerate(events):
            bad = old != color
            node.add(port, bad, f'{int(at["case"]):05d}')
            if sensor == "pulse":
                flag = {"A": 1, "B": 2, "C": 4}[port]
                compare({m: int(seq[t]) & flag for m, seq in masks.items() if m != "case"},
                        bad, errors)
            if bad:
                break
            event = (port, color, empty, motion if sensor == "pulse" else None)
            node = node.advance(event)
    return inspect(tree, world, sensor, n, 0), errors


def intervals(code):
    digits = list(map(int, code))
    n = len(digits)
    jobs = [(i, i + d) for i, d in enumerate(digits) if d]
    busy = [sum(i < t <= end for i, end in jobs) for t in range(n + 1)]
    stop = next((t for t, d in enumerate(digits) if d and busy[t] >= 3), n)
    failed = stop < n
    acts = "".join("A" if d else "." for d in digits[:stop])
    empties = amounts = ""
    for t in range(stop):
        arrivals = sum(end == t for i, end in jobs)
        empties += str(int(arrivals > 0 and busy[t + 1] == 0))
        amounts += str(arrivals if busy[t + 1] > 0 else 0)
    # Starting at the last empty observation, the recurrence min(3,x+a)-b
    # equals the minimum of the unclipped sum and each last possible clip.
    start = empties.rfind("1") + 1
    pulses = [int(val != "0") for val in amounts]
    changes = [int(ch == "A") - out for ch, out in zip(acts, pulses)]
    caps = [3 - pulses[t] + sum(changes[t+1:]) for t in range(start, stop)]
    estimate = min([sum(changes[start:])] + caps)
    return dict(code=code or "-", prior_error=str(stop+1) if failed else "-", use=acts,
                clear=empties, amount=amounts, busy="-" if failed else str(busy[n]),
                estimate="-" if failed else str(estimate))


def single():
    trees = {s: Node() for s in ("clear", "pulse", "count")}
    errors = Counter()
    data = records("variable")
    excluded = size = 0
    for depth in range(7):
        for value in range(5**depth):
            code = ""
            for _ in range(depth):
                value, digit = divmod(value, 5)
                code = str(digit) + code
            row = intervals(code)
            equal(next(data), row, "independent hidden history")
            size += 1
            if row["prior_error"] != "-":
                excluded += 1
                continue
            bad = row["busy"] == "3"
            compare({"inventory": row["estimate"] == "3"}, bad, errors)
            for sensor, root in trees.items():
                node = root
                for action, clear, n in zip(row["use"], row["clear"], row["amount"], strict=True):
                    observation = {"clear": None, "pulse": n != "0", "count": n}[sensor]
                    node = node.advance((action, clear, observation))
                node.add("A", bad, row["code"])
    equal(next(data, None), None, "extra prefix")
    return [inspect(tree, "variable", sensor, size, excluded)
            for sensor, tree in trees.items()], errors


def check():
    rows = records("frontier")
    controls = {}
    for world in ("orders", "with_swap"):
        for sensor in ("clear", "pulse"):
            expected, counts = deployments(world, sensor)
            equal(next(rows), expected, (world, sensor))
            if sensor == "pulse":
                controls[world] = counts
    results, controls["variable"] = single()
    for row in results:
        equal(next(rows), row, row["sensor"])
    equal(next(rows, None), None, "extra boundary")
    for row in records("controls"):
        counts = controls[row["world"]]
        for key in ("missed", "cost"):
            equal(str(counts.pop((row["method"], key))), row[key], "cost up to first error")
    equal(sum(map(len, controls.values())), 0, "missing controls")
    print("independent information limits", 7, "panels and", 19531, "prefixes", flush=True)


if __name__ == "__main__":
    check()
