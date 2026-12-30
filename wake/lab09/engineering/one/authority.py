"""Evaluate an exact grant in a complete, current snapshot supplied by the host.

This pure decision neither authenticates its inputs nor authorizes replay of an
operation whose outcome is unknown. It performs no I/O and retains no grants.
"""

import re

__all__ = ["check"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("principal", "action", "item", "epoch", "active"))


def _validate_scope(principal: object, action: object, item: object) -> None:
    for value in (principal, action, item):
        if type(value) is not str or _ID.fullmatch(value) is None:
            raise ValueError("expected an ASCII identifier")


def _epoch(epoch: object) -> int:
    if type(epoch) is not int or epoch < 1:
        raise ValueError("epoch must be a positive integer")
    return epoch


def check(
    grants: list[dict[str, object]],
    principal: str,
    action: str,
    item: str,
    epoch: int,
) -> dict[str, bool | str]:
    """Check only the latest epoch for the exact principal, action and item.

    Validate every row, raising ValueError for any malformed input. Identical
    duplicates agree. Mixed active flags at the latest epoch deny that epoch.
    A newer unambiguous epoch supersedes an older conflict. Order is immaterial.
    """
    _validate_scope(principal, action, item)
    _epoch(epoch)
    if type(grants) is not list:
        raise ValueError("grants must be a list")

    latest = 0
    flags: set[bool] = set()
    for row in grants:
        if (type(row) is not dict or row.keys() != _FIELDS
                or any(type(k) is not str for k in row)):
            raise ValueError("expected an exact grant record")
        p, a, i = row["principal"], row["action"], row["item"]
        _validate_scope(p, a, i)
        e = _epoch(row["epoch"])
        active = row["active"]
        if type(active) is not bool:
            raise ValueError("active must be a boolean")
        if (p, a, i) != (principal, action, item) or e < latest:
            continue
        if e > latest:
            latest = e
            flags.clear()
        flags.add(active)

    if not latest:
        reason = "no_grant"
    elif epoch < latest:
        reason = "stale_epoch"
    elif epoch > latest:
        reason = "future_epoch"
    elif len(flags) != 1:
        reason = "conflict"
    elif False in flags:
        reason = "revoked"
    else:
        reason = "granted"
    return {"allowed": reason == "granted", "reason": reason}
