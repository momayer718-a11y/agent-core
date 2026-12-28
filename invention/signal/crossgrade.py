"""Second grading implementation written after freezing the entrant and opening the arena."""

from collections import defaultdict


def check(ticket, flags, law):
    now, stream = ticket
    origin = min(t for k, t in stream if k == "C")
    if now - origin < 11:
        return False
    groups = defaultdict(list)
    for (kind, t), meta in zip(stream, flags, strict=True):
        at = t - origin
        if 0 <= at < 11:
            if kind == "H":
                return False
            if kind == "A":
                groups[at].append(meta)
    if not groups:
        return True
    rows = [r for ts in sorted(groups) for r in groups[ts]]
    sent = [x for x in rows if x[0]]
    signed = [x for x in rows if x[4]]
    ready = [x for x in sent if x[4]]
    if law == "W01":
        return all(x[1] and not x[2] for x in sent)
    if law == "W02":
        return not signed
    if law == "W03":
        return all(not row[0] or not row[4] for row in groups[min(groups)])
    if law == "W04":
        return any(not row[0] or (row[1] and not row[4]) for row in groups[max(groups)])
    if law == "W05":
        return not sent or not signed
    if law == "W06":
        return not ready and (len(rows) == 1 or all(not x[3] for x in rows))
    if law == "W07":
        return not ready or any(x[2] and not x[4] for x in sent)
    if law == "W08":
        seen = False
        for minute in sorted(groups):
            seen = seen or any(x[0] for x in groups[minute])
            if seen and any(x[4] for x in groups[minute]):
                return False
        return True
    raise ValueError("unknown law")
