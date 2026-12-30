"""Check one caller-scoped ticket. Coverage and authorization are external."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_EXPECTED = frozenset(("id", "target", "digest", "revision"))
_RECEIPT = _EXPECTED | {"effect", "source"}


def _delivery(record: dict, fields: frozenset[str]) -> tuple[str, str, str, int]:
    if (type(record) is not dict or len(record) != len(fields)
            or any(type(k) is not str for k in record) or record.keys() != fields):
        raise ValueError("invalid delivery fields")
    for key in record:
        value = record[key]
        if key == "revision":
            if type(value) is not int or value <= 0:
                raise ValueError("revision must be a positive integer")
        else:
            pattern = _DIGEST if key == "digest" else _ID
            if type(value) is not str or not pattern.fullmatch(value):
                raise ValueError(f"invalid {key}")
    return record["id"], record["target"], record["digest"], record["revision"]


def assess(expected: dict, rows: list[dict]) -> dict:
    """Return the local verdict and all distinct receiver effect IDs, sorted.

    Each row must describe the same intended delivery, even on a reread.
    A verified snapshot alone proves neither completeness nor ticket ownership.
    Malformed data anywhere raises ValueError. Inputs remain untouched.
    """
    wanted = _delivery(expected, _EXPECTED)
    if type(rows) is not list:
        raise ValueError("rows must be a list")
    seen = set()
    mismatch = False
    for row in rows:
        if _delivery(row, _RECEIPT) != wanted:
            mismatch = True
        seen.add(row["effect"])
    if mismatch or len(seen) > 1:
        state = "conflict"
    elif seen:
        state = "verified"
    else:
        state = "unknown"
    return {"state": state, "effects": sorted(seen)}
