"""Controllers see only the wait length and a frame relative to this arrival."""

from observer import habit


def earlier(view):
    """Look only for a completed gap between earlier arrivals."""
    if len(view) < 4:
        return None
    reference = view[0][0] - view[1][0]
    for k in range(3, len(view)):
        gap = view[k-1][0] - view[k][0]
        if gap < reference:
            return k, reference - gap
    return None


def calendar(wait, view):
    return 0 if earlier(view) else habit(wait, view)


def with_receipt(test):
    """Use an observed lead and a change from the cost of the original trial."""
    def choose(wait, view):
        keep = habit(wait, view)
        if not keep:
            return 0
        cue = earlier(view)
        if cue is None:
            return keep
        index, lead = cue
        elapsed = view[index][3]
        if elapsed is None:
            return keep
        return 0 if test(keep - lead, elapsed - view[2][3]) else keep

    return choose


def fast_return(position, change):
    return change < 0


speed = with_receipt(fast_return)
