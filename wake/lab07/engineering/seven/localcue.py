"""Column evidence at a local decision and an independent audit cutoff."""

_LIMIT = (1 << 63) - 1


def _number(value):
    if type(value) is not int or value < 0 or value > _LIMIT:
        raise ValueError("expected a nonnegative 63-bit integer")


def project(cells: list[list[int] | None], at: int, before: int) -> dict:
    """Return visible values and disjoint zero-based missing and late indices.

    A present cell is [value, local knowledge tick, audit arrival tick].
    The audit includes arrivals strictly before its cutoff. Only then can
    the audit distinguish knowledge at the decision from later knowledge.

    >>> project([], 0, 0)
    {'values': [], 'missing': [], 'late': []}
    >>> project([[0, 4, 4], [2, 5, 5], None, [9, 1, 7]], 4, 7)
    {'values': [0, None, None, None], 'missing': [2, 3], 'late': [1]}
    >>> project([[3, 2, 5], [8, 3, 6]], 2, 5)
    {'values': [None, None], 'missing': [0, 1], 'late': []}
    >>> project([[3, 2, 5], [8, 3, 6]], 2, 7)
    {'values': [3, None], 'missing': [], 'late': [1]}
    """
    _number(at)
    _number(before)
    if type(cells) is not list:
        raise ValueError("expected a list of cells")

    values = [None] * len(cells)
    missing = []
    late = []
    for i, cell in enumerate(cells):
        if cell is None:
            missing.append(i)
            continue
        if type(cell) is not list or len(cell) != 3:
            raise ValueError("expected a three-element cell or None")
        value, known, seen = cell
        _number(value)
        _number(known)
        _number(seen)
        if seen < known:
            raise ValueError("audit arrival precedes local knowledge")
        if seen >= before:
            missing.append(i)
        elif known > at:
            late.append(i)
        else:
            values[i] = value
    return {"values": values, "missing": missing, "late": late}
