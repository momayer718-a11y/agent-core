"""Time shared by all waits and time covered by at least one wait."""

_LIMIT = (1 << 63) - 1


def cover(rows: list[list[int]]) -> dict:
    """Summarize half-open intervals [entry, start) on a common clock.

    Empty rows count toward the minimum and the intersection. Only
    nonempty rows contribute to the union. Touching spans are merged.

    >>> cover([])
    {'common': None, 'shared': 0, 'union': [], 'total': 0, 'floor': None}
    >>> cover([[6, 10], [2, 6]])
    {'common': None, 'shared': 0, 'union': [[2, 10]], 'total': 8, 'floor': 4}
    >>> cover([[1, 8], [4, 9], [3, 7]])
    {'common': [4, 7], 'shared': 3, 'union': [[1, 9]], 'total': 8, 'floor': 4}
    >>> cover([[0, 0], [1, 2], [4, 5]])
    {'common': None, 'shared': 0, 'union': [[1, 2], [4, 5]], 'total': 2, 'floor': 0}
    """
    if type(rows) is not list:
        raise ValueError("expected a list of waits")

    floor = None
    left, right = 0, _LIMIT
    spans = []
    for row in rows:
        if type(row) is not list or len(row) != 2:
            raise ValueError("expected [entry, start]")
        entry, start = row
        if type(entry) is not int or type(start) is not int or not 0 <= entry <= start <= _LIMIT:
            raise ValueError("expected ordered nonnegative 63-bit ticks")
        duration = start - entry
        if floor is None or duration < floor:
            floor = duration
        left = max(left, entry)
        right = min(right, start)
        if duration:
            spans.append((entry, start))

    common = [left, right] if rows and left < right else None
    union = []
    spans.sort()
    for start, end in spans:
        if not union or start > union[-1][1]:
            union.append([start, end])
        elif end > union[-1][1]:
            union[-1][1] = end

    return {
        "common": common,
        "shared": right - left if common else 0,
        "union": union,
        "total": sum(end - start for start, end in union),
        "floor": floor,
    }
