"""Offline outcomes. Counts are kept separate by side and by sign."""

from collections import Counter


def bits(booleans):
    return sum(int(x) << i for i, x in enumerate(booleans))


def stats(scene, stream):
    durations = [d - a for a, h, s, d, k in stream]
    return [sum(durations), max(durations), sum(t > scene.promise() for t in durations),
            sum(r[1] for r in stream), max(r[3] for r in stream), max(r[4] for r in stream)]


def difference(scene, old, new):
    """Return holder, peer deltas. Positive values mean less cost."""
    sides = []
    for s in (scene.side, 1 - scene.side):
        a, b = old[s], new[s]
        before, after = stats(scene, a), stats(scene, b)
        gains = [(x[3] - x[0]) - (y[3] - y[0]) for x, y in zip(a, b, strict=True)]
        sides.append([*(x-y for x, y in zip(before, after)),
                      sum(max(0, v) for v in gains), sum(max(0, -v) for v in gains),
                      bits(v > 0 for v in gains), bits(v < 0 for v in gains),
                      bits(x[3] > y[3] for x, y in zip(a, b)),
                      bits(x[3] < y[3] for x, y in zip(a, b))])
    return sides


def safe(delta):
    return all(r[7] == 0 for r in delta)


def count(delta):
    a, b = delta
    c = Counter(cases=1)
    c["no_slower"] = int(safe(delta))
    c["any_slower"] = 1 - c["no_slower"]
    c["some_faster"] = int(a[6] + b[6] > 0)
    c["unchanged"] = int(not (a[6] + b[6] + a[7] + b[7]))
    c["loss_on_metrics"] = int(min(a[:3] + b[:3]) < 0)
    c["worse_tail"] = int(min(a[1], b[1]) < 0)
    c["extra_late"] = int(min(a[2], b[2]) < 0)
    c["holder_gain_safe"] = int(a[0] > 0 and safe(delta))
    c["strict_both_safe"] = int(a[0] > 0 and b[0] > 0 and safe(delta))
    c["strict_both"] = int(min(a[0], b[0]) > 0 and min(a[1:3] + b[1:3]) >= 0)
    c["transferred"] = int(a[0] > 0 and b[7] > 0)
    c["net_up_but_slower"] = int(a[0]+b[0] > 0 and not safe(delta))
    c["net"] = a[0] + b[0]
    for name, item in zip(("holder", "peer"), delta):
        c[name + "_total_saved"] = item[0]
        c[name + "_saved_on_faster"] = item[6]
        c[name + "_lost_on_slower"] = item[7]
        c[name + "_faster_jobs"] = item[8].bit_count()
        c[name + "_slower_jobs"] = item[9].bit_count()
        c[name + "_earlier_finishes"] = item[10].bit_count()
        c[name + "_later_finishes"] = item[11].bit_count()
        c[name + "_hurt"] = int(min(item[:3]) < 0)
        c[name + "_any_slower"] = int(item[7] > 0)
    return c
