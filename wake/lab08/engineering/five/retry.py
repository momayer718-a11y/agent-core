"""Local retry plans. The caller supplies only a tuning scale and past own jobs."""

from localrule import next_wait


def gap(shape, scale, failures):
    if shape == "fall":
        return max(scale + 1 - failures, 0)
    if shape == "rise":
        return min(failures - 1, scale)
    if shape == "flat":
        return (scale * failures) // 2 - (scale * (failures - 1)) // 2
    if shape == "double":
        return 2 ** (failures - 1)
    if shape == "old":
        return max(5 - failures, 0)
    raise ValueError("unknown shape")


def read(own, now, shape, scale):
    if shape in ("one", "three", "keep"):
        return next_wait(own, now, {"one": 1, "three": 3, "keep": None}[shape])
    best, strikes, left = None, 0, 0
    for a, sub, done in own:
        if not a <= sub < done <= now or sub - a > 1:
            raise ValueError("bad history")
        elapsed = done - sub
        if sub == a:
            if best is not None and elapsed > best + 1:
                strikes += 1
                left = gap(shape, scale, strikes)
            else:
                left = strikes = 0
        elif best is None or elapsed > best:
            left = strikes = 0
        else:
            left = max(0, left - 1)
        best = elapsed if best is None else min(best, elapsed)
    return int(left > 0)
