"""Minimal inconsistent observations and their first arrival times.

An observation has n inputs then n-1 adjacent-pair outputs. Each field has
three states (unknown, observed 0, observed 1), in that order.
"""

from collections import Counter
from csv import writer
from io import StringIO
from itertools import product

CLOCKS = ("immediate", "edge", "reverse", "weave")
DOMAIN = ((0, 1), (0,), (1,))


def family(f):
    if f in (0, 15):
        return "constant"
    if f in (3, 5, 10, 12):
        return "projection"
    if f in (6, 9):
        return "parity"
    # The other eight functions have a unique pair with a special output.
    special = f if f.bit_count() == 1 else f ^ 15
    return "equal_pair" if special in (1, 8) else "transition"


def limits(f, n):
    return {"constant": 1, "projection": 2, "equal_pair": 3,
            "parity": n+1, "transition": n+1}[family(f)]


def times(n):
    first = tuple(3*i+2 for i in range(1, n+1))
    second = tuple(3*(i+2)+2 for i in range(1, n))
    event = first+second
    boundary = first+tuple(t+1 for t in second)
    reverse = tuple(2*max(event)-t for t in event)
    weave = tuple(t+2*i % 9 for i, t in enumerate(first, 1))
    weave += tuple(t+5*i % 10 for i, t in enumerate(second, 3))
    return event, boundary, reverse, weave


def transfer(f):
    """Which latest X can follow a possible set of earlier X?"""
    table = {}
    for states, edge, point in product(range(4), range(3), range(3)):
        after = 0
        for a in range(2):
            if states & (1 << a):
                for b in DOMAIN[point]:
                    if ((f >> (2*a+b)) & 1) in DOMAIN[edge]:
                        after |= 1 << b
        table[states, edge, point] = after
    return table


def fits(transfer_table, n, data):
    states = (3, 1, 2)[data[0]]
    for i in range(1, n):
        states = transfer_table[states, data[n+i-1], data[i]]
    return states != 0


def full_inputs(f, n):
    """Independent truth sets for every visible symbol, including all X words."""
    possible = (1 << (1 << n))-1
    choices = [[possible, 0, 0] for _ in range(2*n-1)]
    bits = format(f, "04b")[::-1]
    for number, x in enumerate(product((0, 1), repeat=n)):
        y = tuple(int(bits[2*a+b]) for a, b in zip(x, x[1:]))
        for i, v in enumerate(x+y):
            choices[i][1+v] |= 1 << number
    return possible, choices


def eliminate(data, masks, ordering):
    """Time at which the last of the full input words is contradicted."""
    alive, allow = masks
    for t, i in ordering:
        alive &= allow[i][data[i]]
        if not alive:
            return t
    return None


def text(data):
    return "".join("?01"[v] for v in data)


def enumerate_one(f, n):
    m = 2*n-1
    timesets = times(n)
    by_seen = [sorted((t, i) for i, t in enumerate(clock)) for clock in timesets]
    powers = [3**(m-1-i) for i in range(m)]
    earliest = {}
    minimal = []
    widths = Counter()
    summary = [[0, 0, 0, 0] for _ in CLOCKS]
    step = transfer(f)
    masks = full_inputs(f, n)
    for code, data in enumerate(product(range(3), repeat=m)):
        if fits(step, n, data):
            certificate = (None,)*len(CLOCKS)
        else:
            # Deleting a visible field reduces its ternary code. Earlier entries
            # therefore contain the minima over all proper inconsistent subsets.
            present = [i for i, v in enumerate(data) if v]
            sub = []
            for i in present:
                smaller = code-data[i]*powers[i]
                if smaller in earliest:
                    sub.append(earliest[smaller])
            if sub:
                certificate = tuple(map(min, zip(*sub)))
            else:
                certificate = tuple(max(clock[i] for i in present) for clock in timesets)
                widths[len(present)] += 1
                minimal.append((f, n, text(data[:n]), text(data[n:]), len(present), *certificate))
            earliest[code] = certificate
        for k, order in enumerate(by_seen):
            observed = eliminate(data, masks, order)
            if observed != certificate[k]:
                raise ValueError((f, n, text(data), CLOCKS[k], certificate[k], observed))
            if observed is not None:
                delta = observed-certificate[0]
                assert delta >= 0
                s = summary[k]
                s[0] += observed
                s[1] += int(delta > 0)
                s[2] += delta
                s[3] = max(s[3], delta)
    maximum = max(widths)
    if maximum != limits(f, n):
        raise ValueError(("counterexample", f, n, maximum, limits(f, n)))
    count = 3**m
    size = (f, family(f), n, count, len(earliest), count-len(earliest), len(minimal),
            maximum, *(widths[i] for i in range(1, 7)))
    clocks = [(f, n, name, count, len(earliest), *values)
              for name, values in zip(CLOCKS, summary, strict=True)]
    return size, minimal, clocks


def table(head, records):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    fields = head.split()
    out.writerow(fields)
    for row in records:
        assert len(row) == len(fields)
        out.writerow(row)
    return buf.getvalue()


def outputs():
    sizes, cases, timesheet = [], [], []
    for f, n in product(range(16), range(2, 6)):
        result, witnesses, timing = enumerate_one(f, n)
        sizes.append(result)
        cases.extend(witnesses)
        timesheet.extend(timing)
    assert sum(row[3] for row in sizes) == 354240
    assert sum(row[3] for row in timesheet) == 1416960
    return {
        "widths.csv": table("f family n observations inconsistent compatible minimal "
                            "largest size1 size2 size3 size4 size5 size6", sizes),
        "witnesses.csv": table("f n x y size immediate edge reverse weave", cases),
        "times.csv": table("f n clock observations inconsistent arrival_sum "
                           "backdated earlier_ticks max_advance", timesheet),
    }


if __name__ == "__main__":
    for title, data in outputs().items():
        print(title, len(data))
