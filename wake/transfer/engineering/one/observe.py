"""Observation-only grouping. Only external version, total and service traces enter."""


def group(records):
    """records maps a version label to (total storage, aligned output logs)."""
    by_capacity = {}
    by_count = {}
    by_trace = {}
    for name in sorted(records):
        total, series = records[name]
        counts = tuple((sum(y >> 1 for y in line), sum(y & 1 for y in line))
                       for line in series)
        for target, signature in ((by_capacity, total), (by_count, (total, counts)),
                                  (by_trace, (total, series))):
            target.setdefault(signature, []).append(name)
    result = {}
    for mode, index in (("capacity", by_capacity), ("totals", by_count), ("trace", by_trace)):
        result[mode] = {name: members[0] for members in index.values() for name in members}
    return result
