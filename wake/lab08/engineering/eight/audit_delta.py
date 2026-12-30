"""Independent check by adding durations first, then comparing the timelines."""

from itertools import product
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from waitdelta import decompose


LAST = (1 << 63) - 1


def packet(origin, values):
    data = []
    key = []
    for j, (a, b, c) in enumerate(values):
        name = "d" + str(j)
        path = [origin]
        for width in (a, b, c):
            path.append(path[-1] + width)
        data.append(dict(times=path, id=name))
        ref = values[0]
        diff = [a - ref[0], b - ref[1], c - ref[2]]
        key.append(dict(id=name, delta=diff + [sum(diff)], parts=[a, b, c, a + b + c]))
    if decompose(data) != key:
        raise ArithmeticError("duration disagreement")


def census():
    report = ["ready,valid_paths,ordered_pairs,checks"]
    for r in range(10):
        choices = [x for x in product(range(10 - r), repeat=3) if sum(x) <= 9 - r]
        pairs = 0
        for x, y in product(choices, repeat=2):
            packet(r, [x, y])
            packet(LAST - 9 + r, [y, x])
            pairs += 1
        report.append(f"{r},{len(choices)},{pairs},{2 * pairs}")
    packet(0, [(k, 40000 - k, (k + 1) % 97) for k in range(40001)])
    packet(LAST, [])
    return "\n".join(report) + "\n"


def invalid():
    # Every arrangement from four ticks, with all common origins and inversions.
    accepted = refused = 0
    for a, b, c, d in product(range(4), repeat=4):
        x = [a, b, c, d]
        for origin in range(4):
            ok = a == origin and sorted(x) == x
            try:
                decompose([dict(id="b", times=[origin] * 4), dict(id="x", times=x)])
            except ValueError:
                if ok:
                    raise
                refused += 1
            else:
                if not ok:
                    raise ArithmeticError("unsound ordering")
                accepted += 1
    return f"{accepted},{refused}"


def processes():
    lines = ["run,accepted,rejected"]
    for n in range(2):
        cmd = [sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()), "small"]
        count = subprocess.check_output(cmd, text=True).strip()
        if count != "35,989":
            raise ArithmeticError("fresh process")
        lines.append(f"{n},{count}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["small"]:
        print(invalid())
    else:
        print(census() + processes(), end="")
