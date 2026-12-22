"""Recover one bulletin using only the desk's advertised evidence."""

_FIELDS = ("request_id", "slot", "revision", "body")


def _matches(row, target):
    return isinstance(row, dict) and all(
        type(row.get(field)) is type(target[field]) and row[field] == target[field]
        for field in _FIELDS
    )


def _inspect(rows, target):
    if not isinstance(rows, list):
        return "unknown"
    relevant = []
    for row in rows:
        if not isinstance(row, dict) or not all(field in row for field in _FIELDS):
            return "unknown"
        if row["request_id"] == target["request_id"] or (
            row["slot"] == target["slot"] and row["revision"] == target["revision"]
        ):
            relevant.append(row)
    if not relevant:
        return "absent"
    if len(relevant) == 1 and _matches(relevant[0], target):
        return "present"
    return "conflict"


def solve(job, call):
    """Return 'done' only on a matching commit or an unambiguous positive read."""
    packet = job["packet"]
    keyed = job.get("keyed") is True
    audit = job.get("audit") is True
    read = "audit" if audit else "lookup"
    left = min(4, job.get("remaining", 4))
    action = "retry" if keyed and not audit and left == 1 else read

    while left > 0:
        left -= 1
        try:
            reply = call(action)
        except (OSError, RuntimeError):
            # A failed call may have committed. Re-establish evidence first.
            reply = None
        if not isinstance(reply, dict):
            reply = {}

        if action == "wait":
            action = read
            continue

        if action == "retry":
            receipt = reply.get("receipt")
            if receipt is not None:
                return "done" if _matches(receipt, packet) else "defer"
            action = "retry" if keyed and not audit else read
            continue

        if audit and reply.get("busy") is not False:
            if keyed and left == 1:
                action = "retry"
            else:
                action = "wait" if reply.get("busy") is True and left >= 2 else read
            continue

        status = _inspect(reply.get("rows"), packet)
        if status == "conflict":
            return "defer"
        if status == "present":
            # Append-only, one original request, no unrelated writers.
            return "done"
        if keyed or (audit and status == "absent"):
            action = "retry"
        else:
            # A stale negative read never licenses an unkeyed retry.
            action = "wait" if not audit and left >= 2 else read
    return "defer"
