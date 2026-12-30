"""One anonymous local rule. No other state, imports or caller information."""


def decide(arrival, completed):
    """Return 1 for one turn, 0 for direct submission.

    completed holds own (original arrival, completion) pairs in arrival order.
    The caller has disclosed only the local completions visible by arrival.
    """
    if not completed:
        return 0
    span = [end-start for start, end in completed if end <= arrival]
    return int(bool(span) and span[-1] > 2*min(span))
