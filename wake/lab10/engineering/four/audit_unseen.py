"""Enumerate the individual legal arrival dates in a small calendar."""

from itertools import product


def check(openings):
    intervals = [(a, b) for a in range(4) for b in range(a, 4)]
    trials = pairs = 0
    for before in range(6):
        takes = {f"t{d}": d for d in reversed(range(before))}
        for left, right in product(intervals, repeat=2):
            windows = {"z": list(left), "A": list(right)}
            for stamps in product([None, *range(before)], repeat=2):
                through = {s: v for s, v in zip(windows, stamps) if v is not None}
                expected = {k: {q: [] for q in sorted(takes)} for k in ("waiting", "late")}
                for name, t in takes.items():
                    for key in ("A", "z"):
                        a, b = windows[key]
                        dates = {t + delay for delay in range(a, b + 1)}
                        not_yet = dates.difference(range(before))
                        uncovered = dates.difference(range(through.get(key, -1) + 1))
                        if not_yet:
                            expected["waiting"][name].append(key)
                        elif uncovered:
                            expected["late"][name].append(key)
                        pairs += 1
                actual = openings(takes, windows, through, before)
                if actual != expected:
                    raise ValueError((before, windows, through, expected, actual))
                trials += 1
    if trials != 9100:
        raise ValueError("incomplete calendar")
    print("calendar checks", trials, "inputs", pairs, "pairs", flush=True)


if __name__ == "__main__":
    from unseen import openings

    check(openings)
