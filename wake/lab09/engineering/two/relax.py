"""Perturb the structural prior, keeping the first restoration example fixed."""

from csv import writer
from io import StringIO
from itertools import permutations, product


def admissible(older):
    # Position zero is A. The rows observed in A,B,C order were ??0,111,?01.
    return older[0] < 4 and older[1] == 7 and older[2] in (4, 5)


def word(x):
    return f"{x:03b}"[::-1]


def rows():
    count = 0
    selected = []
    for t1, t2, t3 in permutations(range(1, 8), 3):
        count += 1
        old = (t1, t1 ^ t2, t2 ^ t3)
        if admissible(old):
            selected.append((t1, t2, t3, *old, t2, old[2] & 1, int(bool(t2 & 3))))
    assert count == 210
    return selected


def independent():
    # Construct every completion of the three blanks and propagate side labels.
    answers = []
    for a, b, c in product((0, 1), repeat=3):
        h = ((a, b, 0), (1, 1, 1), (c, 0, 1))
        sites = [(0, 0, 0)]
        for record in h:
            sites.append(tuple((x+y) % 2 for x, y in zip(sites[-1], record)))
        if len(set(sites)) == 4:
            as_int = lambda v: v[0]+2*v[1]+4*v[2]
            answers.append((*map(as_int, sites[1:]), *map(as_int, h),
                            as_int(sites[2]), c, int(any(sites[2][:2]))))
    return sorted(answers)


def result():
    selected = rows()
    assert selected == independent()
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    out.writerow("t1 t2 t3 old01 old12 old23 future02 late_A23 live_copy".split())
    for values in selected:
        out.writerow([*map(word, values[:7]), *values[7:]])
    return buf.getvalue()


if __name__ == "__main__":
    print(result(), end="")
