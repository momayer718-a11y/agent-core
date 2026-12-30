"""Count all orders of nine permanent withdrawals, merging identical states."""
from collections import Counter
from math import factorial

from supply import ALL, ASSIGNMENTS, LOTS, NAMES, offers, records, text_rows, triggered

ORDERS = factorial(9)
DIAGONAL = ASSIGNMENTS[0]
ROW = 7
POLICIES = ("first", "last", "least_overlap")


def advance(policy, state, removed):
    live, watch, sign = state
    new = live ^ removed
    check = sign and triggered(watch, removed)
    if check:
        choices = offers(new)
        sign = bool(choices)
        if sign and policy != "fixed":
            if policy == "first":
                watch = choices[0]
            elif policy == "last":
                watch = choices[-1]
            elif policy == "least_overlap":
                watch = min(choices, key=lambda x: (x & watch).bit_count())
            else:
                raise ValueError("Invalid renewal")
    # After a negative answer the process needs no more queries in this world.
    return (new, watch if sign else 0, sign), check


def simulate(policy, start, keep=False):
    current = Counter({(ALL, start, True): 1})
    shortest = {(ALL, start, True): ()}
    daily = []
    first = empty = None
    for day in range(1, 10):
        suffixes = factorial(9-day)
        following = Counter()
        leads = {}
        yes = missed = wrong = calls = 0
        for state, count in current.items():
            old = state[0]
            for remove in LOTS:
                if not old & remove:
                    continue
                after, check = advance(policy, state, remove)
                live, _, sign = after
                truth = bool(offers(live))
                if truth and not sign:
                    raise AssertionError("A deletion created a feasible assignment")
                following[after] += count
                false_claim = sign and not truth
                onset = false_claim and bool(offers(old))
                yes += count * truth
                calls += count * check
                wrong += count * false_claim
                missed += count * onset
                if keep:
                    path = (*shortest[state], remove)
                    if after not in leads or path < leads[after]:
                        leads[after] = path
                    if onset and (first is None or (len(path), path) < (len(first), first)):
                        first = path
                    if false_claim and not live and (empty is None or path < empty):
                        empty = path
        current, shortest = following, leads
        if sum(current.values()) * suffixes != ORDERS:
            raise AssertionError("Lost orders")
        daily.append((policy, start, day, *(v * suffixes for v in (yes, missed, wrong, calls))))
    row = (policy, start, start.bit_count(), ORDERS, sum(r[4] for r in daily),
           daily[-1][5], sum(r[5] for r in daily), sum(r[6] for r in daily))
    return row, daily, first, empty


def trace(label, order, policy, start):
    state = ALL, start, True
    for tick, removed in enumerate(order, 1):
        old = state[1]
        state, called = advance(policy, state, removed)
        live, watch, sign = state
        choices = offers(live)
        yield (label, policy, start, tick, NAMES[removed], live, old, int(called),
               watch, choices[0] if choices else 0, int(bool(choices)), int(sign))


def run():
    results = []
    rows = []
    logs = []
    for watch in range(512):
        keep = watch in (ROW, DIAGONAL, ALL)
        item, daily, first, empty = simulate("fixed", watch, keep)
        results.append(item)
        if keep:
            rows.extend(daily)
        if first:
            order = (*first, *(b for b in LOTS if b not in first))
            logs.extend(trace("earliest", order, "fixed", watch))
        if empty:
            for mode in ("fixed", "first"):
                logs.extend(trace("empty", empty, mode, watch))
    for policy in POLICIES:
        start = ASSIGNMENTS[-1] if policy == "last" else DIAGONAL
        item, daily, _, _ = simulate(policy, start)
        results.append(item)
        rows.extend(daily)
    return {
        "withdrawal.csv": text_rows("policy,watch,size,orders,ever,terminal,wrong_reads,rechecks",
                                    results),
        "days.csv": text_rows("policy,watch,day,true_orders,first_wrong,wrong_reads,rechecks", rows),
        "withdrawal_examples.csv": text_rows(
            "case,policy,start,day,removed,live,before,rechecked,after,first_feasible,truth,sign", logs),
    }


if __name__ == "__main__":
    print(run()["withdrawal.csv"], end="")
