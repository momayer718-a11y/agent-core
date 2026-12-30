"""Read-only reconciliation of a host-supplied receiver snapshot."""

import re


_EXPECTED = frozenset({"id", "target", "digest", "revision"})
_OBSERVED = _EXPECTED | {"origin"}


def _identifier(value: object, field: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError(f"{field} must be an ASCII identifier")
    return value


def _read(
    row: object, location: str, *, observed: bool
) -> tuple[str, tuple[str, str, int]]:
    fields = _OBSERVED if observed else _EXPECTED
    if type(row) is not dict or row.keys() != fields:
        raise ValueError(f"{location} must have exactly the required fields")
    key = _identifier(row["id"], f"{location}.id")
    target = _identifier(row["target"], f"{location}.target")
    if observed:
        _identifier(row["origin"], f"{location}.origin")
    digest, revision = row["digest"], row["revision"]
    if type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError(f"{location}.digest must be 64 lowercase hex digits")
    if type(revision) is not int or revision <= 0:
        raise ValueError(f"{location}.revision must be a positive integer")
    return key, (target, digest, revision)


def reconcile(
    expected: list[dict[str, object]], observations: list[dict[str, object]]
) -> dict[str, str]:
    """Classify each planned ID against one snapshot, in ASCII ID order.

    A single exact row is verified. Absence is unknown. A mismatch or any
    duplicate is a conflict, even when both rows have the same origin.
    Malformed inputs, duplicate plans and unplanned IDs raise ValueError.

    The host must establish receiver identity, independence, authorization
    and scope. An origin string cannot prove any of these. No result grants
    permission to write or retry. Pass a fresh full snapshot on each call.
    """
    if type(expected) is not list or not expected:
        raise ValueError("expected must be a nonempty list")
    if type(observations) is not list:
        raise ValueError("observations must be a list")

    plan: dict[str, tuple[str, str, int]] = {}
    for i, row in enumerate(expected):
        key, payload = _read(row, f"expected[{i}]", observed=False)
        if key in plan:
            raise ValueError(f"expected[{i}] repeats a planned ID")
        plan[key] = payload

    result = {key: "unknown" for key in sorted(plan)}
    for i, row in enumerate(observations):
        key, payload = _read(row, f"observations[{i}]", observed=True)
        if key not in plan:
            raise ValueError(f"observations[{i}] has an unplanned ID")
        # Only the first observation can verify. Validate every later row too.
        if result[key] == "unknown" and payload == plan[key]:
            result[key] = "verified"
        else:
            result[key] = "conflict"
    return result
