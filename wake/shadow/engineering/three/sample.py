"""Three reads of the same frozen proposals. The last two are alternatives."""

from firstloss import score


def sample():
    rows = [
        {"proposal": None, "outcome": "L", "hold": True},
        {"proposal": "L", "outcome": None, "hold": True},
        {"proposal": "R", "outcome": "R", "hold": False},
        {"proposal": "L", "outcome": "R", "hold": False},
    ]
    for value in (None, "L", "R"):
        updated = [dict(r, outcome=value) if i == 1 else r for i, r in enumerate(rows)]
        yield value, updated, score(updated)


if __name__ == "__main__":
    for receipt, _, result in sample():
        print(receipt, result)
