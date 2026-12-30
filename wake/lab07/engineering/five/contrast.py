"""One rule with two definitions of a comparable earlier local receipt."""


def contrast(by_gap):
    def decide(now, past):
        if not past:
            return 0
        gap = now - past[-1][0]
        immediate = []
        delayed = []
        seen = set()
        previous = None
        for arrival, hold, finish in past:
            elapsed = finish - arrival
            if hold == 0:
                seen.add(elapsed)
            if not by_gap or (previous is not None and arrival - previous == gap):
                (delayed if hold else immediate).append(elapsed)
            previous = arrival
        if len(seen) < 2 or not immediate or min(immediate) <= 3:
            return 0
        return int(not delayed or max(delayed) < min(immediate))

    return decide


def pooled(unused):
    return contrast(False)


def interval(unused):
    return contrast(True)
