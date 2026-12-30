"""Reconstruct the command pilot's expected outcomes without running the commands."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def independent():
    # One source is exposed six times per run. Its scheduling between other
    # sources does not change the preceding size of this particular file.
    expected = {}
    for case, keep, period in [
        ("cycle3", 6, 3),
        ("cycle4", 6, 4),
        ("cycle5", 6, 5),
        ("normal", 3, 4),
        ("brief", 4, 4),
        ("duplicate", 3, 4),
        ("spacing", 3, 4),
    ]:
        row = 0
        first = 0
        flagged = missed = cost = rejected = 0
        length = 2
        for j in range(1, 7):
            held = length > 166
            row = row % keep + 1
            failed = row > period or (case == "duplicate" and j in [2, 3])
            if failed and not first:
                first = j
                flagged = int(held)
            rejected += int(failed)
            cost += int(held and not failed)
            missed += int(failed and not held)
            length = 2 + 92 * row if case == "spacing" else 1 + 55 * row
        expected[case] = {
            "sessions": 8,
            "calls": 192,
            "first": 8 * int(bool(first)),
            "flagged": 8 * flagged,
            "rejected": 8 * rejected,
            "remaining": 8 * missed,
            "false_holds": 8 * cost,
            "other_holds": 0,
        }
    return expected


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    observed = json.loads((HERE / "matrix.json").read_bytes())
    assert observed["training_calls"] == 24
    assert independent() == observed["data"]
    assert all(observed["predictions"].values())
    print("All seven conditions, 56 sessions, 1344 new calls match independent counts")
