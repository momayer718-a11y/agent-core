"""Local choices. Entries of past are (own arrival, own hold, own completion)."""


def recent(past, now, mismatched=False):
    """Spend the signal once. Return a hold and the position supplying the evidence."""
    if not past:
        return 0, None
    interval = now - past[-1][0]
    for i in range(len(past)-1, 0, -1):
        arrived, waited, finished = past[i]
        same = arrived - past[i-1][0] == interval
        if same != mismatched:
            return int(waited == 0 and finished-arrived > 1), i
    return 0, None
