"""Past-only rolling interarrival comparisons, in exact integer ticks."""

from heapq import heapify, heappop, heappush

_MAX = (1 << 63) - 1


def gaps(arrivals: list[int], window: int) -> list[dict[str, int | bool | None]]:
    """Compare each gap to the median of up to window strictly earlier gaps.

    The first arrival has no gap. Until both a gap and a historical reference
    exist, early is unknown. Values are never converted to floating point.
    """
    if type(arrivals) is not list:
        raise ValueError("arrivals must be a list")
    if type(window) is not int or not 1 <= window <= _MAX:
        raise ValueError("invalid window")

    # Split the active pairs (gap, index) at the median. Negate both fields
    # for the lower max heap, so identical lengths expire independently.
    lower, upper = [], []
    low_size = high_size = 0
    result = []
    previous = None
    for i, tick in enumerate(arrivals):
        if type(tick) is not int or not 0 <= tick <= _MAX:
            raise ValueError("invalid arrival")
        if previous is None:
            result.append({"gap": None, "median2": None, "early": None})
            previous = tick
            continue
        if tick <= previous:
            raise ValueError("arrivals must be strictly increasing")
        gap = tick - previous
        previous = tick

        # Read before inserting, including the oldest still eligible gap.
        median2 = None
        if low_size:
            median2 = -lower[0][0] + (upper[0][0] if low_size == high_size else -lower[0][0])
        result.append({"gap": gap, "median2": median2,
                       "early": None if median2 is None else 2 * gap < median2})

        if not lower or (-gap, -i) >= lower[0]:
            heappush(lower, (-gap, -i))
            low_size += 1
        else:
            heappush(upper, (gap, i))
            high_size += 1

        # Only the live sizes count. Buried expired entries are removed
        # when exposed or by an occasional linear rebuild.
        expired = i - window
        if expired > 0:
            old = arrivals[expired] - arrivals[expired - 1]
            if (-old, -expired) >= lower[0]:
                low_size -= 1
            else:
                high_size -= 1
            while lower and -lower[0][1] <= expired:
                heappop(lower)
            while upper and upper[0][1] <= expired:
                heappop(upper)

        if low_size > high_size + 1:
            neg, pos = heappop(lower)
            heappush(upper, (-neg, -pos))
            low_size -= 1
            high_size += 1
            while lower and -lower[0][1] <= expired:
                heappop(lower)
        elif low_size < high_size:
            value, pos = heappop(upper)
            heappush(lower, (-value, -pos))
            low_size += 1
            high_size -= 1
            while upper and upper[0][1] <= expired:
                heappop(upper)

        if len(lower) + len(upper) > 2 * window:
            lower = [p for p in lower if -p[1] > expired]
            upper = [p for p in upper if p[1] > expired]
            heapify(lower)
            heapify(upper)
    return result
