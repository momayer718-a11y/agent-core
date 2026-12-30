"""Cost and recurrence ablations. Inputs contain own previous work only."""

from localrule import recent


def _choose(past, now, mismatched, width, compare_cost):
    if len(past) <= width:
        return 0, None
    arrivals = [p[0] for p in past]+[now]

    def signature(i):
        return tuple(arrivals[i-j]-arrivals[i-j-1] for j in range(width))

    key = signature(len(past))
    held = None
    for i in range(len(past)-1, width-1, -1):
        if (signature(i) == key) == mismatched:
            continue
        time, hold, end = past[i]
        elapsed = end-time
        if not compare_cost:
            return int(hold == 0 and elapsed > 1), i
        if hold:
            if held is None:
                held = elapsed
            continue
        fastest = min(finish-start for start, waited, finish in past if not waited)
        allow = elapsed > fastest+1 and (held is None or held < elapsed)
        return int(allow), i
    return 0, None


def double(past, now, mismatched=False):
    return _choose(past, now, mismatched, 2, False)


def reserve(past, now, mismatched=False):
    return _choose(past, now, mismatched, 1, True)


def contrast(past, now, mismatched=False):
    return _choose(past, now, mismatched, 2, True)


MAIN = {"recent": recent, "contrast": contrast}
ALL = {**MAIN, "double": double, "reserve": reserve}
