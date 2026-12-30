"""Find the earliest observed disagreement without skipping missing evidence."""


_MAX_TICK = (1 << 63) - 1


def locate(equalities: list[bool | None]) -> dict:
    """Report the first known difference, first gap, and certainty of the first.

    An earlier gap leaves the position unresolved even if a later difference
    has already been observed. Empty sequences agree.
    """
    if type(equalities) is not list:
        raise ValueError("expected a list of comparison results")
    first = gap = None
    for i, value in enumerate(equalities):
        if value is None:
            if gap is None:
                gap = i
        elif value is False:
            if first is None:
                first = i
        elif value is not True:
            raise ValueError("expected a boolean or None")

    if first is not None and (gap is None or first < gap):
        state = "different"
    elif first is None and gap is None:
        state = "same"
    else:
        state = "unknown"
    return {"first": first, "gap": gap, "state": state}


def _pair(left, right):
    if type(left) is not list or type(right) is not list or len(left) != len(right):
        raise ValueError("expected equal-length lists")


def _cell(value):
    if value is not None and (type(value) is not int or not 0 <= value <= _MAX_TICK):
        raise ValueError("expected a tick or None")


def diff(left: list, right: list) -> list[int] | None:
    """Find the first unequal cell in row-major order, using zero-based indices.

    Corresponding rows must have equal length. Here None is a comparable
    cell value. Validate both tables in full even after finding a difference.
    """
    _pair(left, right)
    first = None
    for i, (a, b) in enumerate(zip(left, right)):
        _pair(a, b)
        for j, (x, y) in enumerate(zip(a, b)):
            _cell(x)
            _cell(y)
            if first is None and x != y:
                first = [i, j]
    return first
