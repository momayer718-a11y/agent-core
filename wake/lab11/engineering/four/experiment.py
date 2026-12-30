"""Development and reusable scorer. The sender and the reader run in separate processes."""

from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path
import subprocess
import sys

from plant import KINDS, LABELS, Plant, causes, profiles, training, warm
from reader import learn

HERE = Path(__file__).resolve().parent


def require(value, message):
    if not value:
        raise AssertionError(message)


def old_tables():
    return {str(n): {kind: learn(training(kind, n)) for kind in KINDS} for n in (3, 4)}


class Peer:
    def __init__(self, role):
        self.proc = subprocess.Popen([sys.executable, "-B", "-S", "-I", str(HERE / "reader.py"), role],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, encoding="ascii")
        self.cache = {}

    def ask(self, *packet):
        # Same visibility, same question. A cached reply cannot add hidden inputs.
        wire = json.dumps(packet, sort_keys=True, separators=(",", ":"))
        if wire not in self.cache:
            self.proc.stdin.write(wire+"\n")
            self.proc.stdin.flush()
            self.cache[wire] = json.loads(self.proc.stdout.readline())
        return self.cache[wire]

    def close(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        require(self.proc.wait(timeout=60) == 0, "peer failed")


def histories(rows, delayed=None, lost=(), extra=None):
    n = len(rows)
    inside = {k: [] for k in ("A", "B")}
    outside = []
    for q, row in enumerate(rows):
        start = row["start"]
        for name in inside:
            tick = row["sent"][name]
            moves = row["moves"][name] + int(q == 0 and name == extra)
            inside[name].append([start, tick, tick+1, moves])
        at = row["pickup"]
        seen = at+1
        if delayed and q == delayed[0]:
            seen = max(seen, delayed[1])
        outside.append(None if q in lost else [start, at, seen])
    require(all(r[2] < 6*n for rows in inside.values() for r in rows), "sender time")
    return inside, outside


def divergence(inside):
    for a, b in zip(inside["A"], inside["B"], strict=True):
        if a[1] != b[1]:
            return min(a[1], b[1]), max(a[2], b[2])
    return None, None


def stamp(reader, old, messages, outside, methods, j, plans, notes=None):
    before = 6*(len(outside)+j)
    visible = [r if r and r[2] < before else None for r in outside]
    for method in methods:
        if method in plans:
            continue
        symbol = messages.get(method) if method not in ("checked", "fill") else messages["point"]
        name, slow, fast = reader.ask(old, method, symbol, visible)
        if name is not None or method == "public":
            plans[method] = (name, j, slow, fast)
        if notes is not None:
            notes.append(dict(op="decision", at=before, method=method, packet=symbol,
                              seen=visible, selected=name, slow=slow, fast=fast))


def run_case(kind, old, a, b, outlet, pressure, order, methods, sender, reader,
             dock=(), delayed=None, lost=(), extra=None, log=False):
    n = len(a)
    notes = [] if log else None
    plant = Plant(kind, a, b, outlet, dock=dock)
    trace = warm(plant, n)
    local, receipts = histories(trace, delayed, lost, extra)
    msgs = sender.ask(old, local)
    if log:
        notes.append(dict(op="handoff", at=6*n, inside=local, alternatives=msgs))
    plans = {}
    for j in range(n+1):
        stamp(reader, old, msgs, receipts, methods, j, plans, notes)
        if j == n:
            break
        q = order[j]
        tick = 6*(n+j)+1
        if log:
            notes.append(dict(op="request", at=tick, q=q, old=old["table"][q]))
        result = plant.step(q, tick, True, pressure)
        trace.append(result)
        if log:
            notes.append(dict(op="result", at=result["deadline"], q=q,
                              pickup=result["pickup"], answer=result["answer"]))
    # Only the scorer sees failures, hidden outlet, and line interventions.
    errors = [r for r in trace if old["table"][r["q"]] is not None
              and old["table"][r["q"]] != r["answer"]]
    require(all(r["start"] > 6*n for r in errors), "error before the handoff")
    target, both = causes(kind, a, b, outlet, pressure, order, trace, dock)
    result = dict(target=target, joint=both, split=divergence(local),
                  first=errors[0]["start"] if errors else None,
                  first_q=errors[0]["q"] if errors else None,
                  bad=sum(1 << r["q"] for r in errors),
                  unanswered=sum(old["table"][r["q"]] is None for r in trace),
                  methods=plans, symbol=msgs["point"])
    return result, notes


def mark(x):
    return "-" if x is None else str(x)


def blank():
    return dict(decisions=Counter(), trace=Counter(), lead=Counter(),
                slow=Counter(), fast=Counter(), rotating_slow=Counter())


def add_scopes(report, mask, actual, n, left):
    errors = actual["bad"]
    wrong = errors.bit_count()
    first = 0 if actual["first_q"] is None else 1 << actual["first_q"]
    held = (mask & left).bit_count()
    caught = (errors & mask & left).bit_count()
    hits = int(bool(first & mask & left))
    report["held"] += held
    report["caught"] += caught
    report["cost"] += held-caught
    report["retained"] += 2*n-actual["unanswered"]-wrong-held+caught
    report["missed"] += wrong-caught
    report["first_caught"] += hits
    report["clean_cost"] += held if wrong == 0 else 0


def measure(report, method, actual, order):
    n = len(order)
    t = actual["first"]
    choice, step, slow, fast = actual["methods"].get(method, (None, None, 0, 0))
    at = None if step is None or choice is None else 6*(n+step)
    true = actual["target"]
    right = choice == true
    decided = choice is not None
    early = decided and t is not None and at < t
    label = "/".join(map(mark, (*actual["split"], at, choice, true, t)))
    report["trace"][label] += 1
    counts = report["decisions"]
    counts["named"] += int(decided)
    counts["right"] += int(right)
    counts["wrong"] += int(decided and not right)
    counts["unresolved"] += int(not decided)
    counts["clean_named"] += int(decided and t is None)
    counts["early_right"] += int(early and right)
    counts["early_wrong"] += int(early and not right)
    counts["late"] += int(decided and t is not None and not early)
    counts["never_on_error_runs"] += int(not decided and t is not None)
    # On the identical choice occasions, one fixed-name control always
    # answers A and one always B. Sum their two denominators.
    counts["equal_named"] += 2*int(decided)
    counts["equal_right"] += int(decided and true in ("A", "B"))
    counts["equal_early_right"] += int(early and true in ("A", "B"))
    if early and right:
        report["lead"][str(t-at)] += 1

    remaining = order[step:] if step is not None else order
    left = sum(1 << q for q in remaining)
    add_scopes(report["slow"], slow, actual, n, left)
    add_scopes(report["fast"], fast, actual, n, left)
    # Twelve shifts over 1, 2, 3 or 4 positions. Each remaining identity
    # occurs equally often, so totals can be calculated by inclusion count.
    h = (slow & left).bit_count()
    each = 12*h//len(remaining) if remaining else 0
    gain = each*(actual["bad"] & left).bit_count()
    bad = actual["bad"].bit_count()
    first = actual["first_q"]
    ctrl = report["rotating_slow"]
    ctrl["held"] += 12*h
    ctrl["caught"] += gain
    ctrl["cost"] += 12*h-gain
    ctrl["retained"] += 12*(2*n-actual["unanswered"]-bad-h)+gain
    ctrl["missed"] += 12*bad-gain
    ctrl["first_caught"] += each*int(first in remaining)
    ctrl["clean_cost"] += 12*h if bad == 0 else 0


def scenarios(n):
    for a, b, owner, flip in product(profiles(n), profiles(n), LABELS, (False, True)):
        if flip:
            yield b, a, ("B" if owner == "A" else "A"), {}
        else:
            yield a, b, owner, {}


def cohort(kind, n, old, cases, methods, peers):
    reports = {method: blank() for method in methods}
    totals, first, split, truth = Counter(), Counter(), Counter(), Counter()
    for a, b, owner, settings in cases:
        for pressure, order in product((False, True), permutations(range(n))):
            outcome, _ = run_case(kind, old, a, b, owner, pressure, order, methods, *peers, **settings)
            totals["runs"] += 1
            totals["requests"] += 2*n
            totals["unanswered"] += outcome["unanswered"]
            totals["clean"] += int(outcome["first"] is None)
            totals["wrong"] += outcome["bad"].bit_count()
            totals["joint_effect"] += int(outcome["joint"])
            first[mark(outcome["first"])] += 1
            split["/".join(map(mark, outcome["split"]))] += 1
            truth[outcome["target"]] += 1
            for method, report in reports.items():
                measure(report, method, outcome, order)
    for report in reports.values():
        require(sum(report["trace"].values()) == totals["runs"], "trace coverage")
        require(12*report["slow"]["held"] == report["rotating_slow"]["held"], "hold budget")
    return dict(totals=totals, first=first, divergence=split, truth=truth, methods=reports)


def suite(n):
    tables = json.loads((HERE / "old.json").read_bytes())[str(n)]
    methods = ["point", "latest", "busy", "public"]
    if n == 4:
        methods.append("folded")
    peers = (Peer("send"), Peer("read"))
    try:
        output = {k: cohort(k, n, tables[k], scenarios(n), methods, peers) for k in KINDS}
    finally:
        for peer in peers:
            peer.close()
    return output


if __name__ == "__main__":
    print(json.dumps(suite(3), sort_keys=True, indent=2))
