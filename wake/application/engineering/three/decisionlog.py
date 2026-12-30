"""Replay already ordered predictions and observations without doing I/O.

The input order breaks ties within a tick. Replay checks the supplied record,
not whether a result was accessible elsewhere when the prediction was made.
"""

import re

__all__ = ["replay"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_PREDICT = {"op", "id", "tick", "query", "version", "input", "proposal", "hold"}
_OBSERVE = {"op", "id", "tick", "outcome"}


def _matches(value: object, pattern: re.Pattern) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def replay(events: list[dict]) -> list[dict]:
    """Return fresh rows in prediction order, raising ValueError on invalid input.

    A prediction ID is unique across versions. Feedback may arrive out of
    prediction order, once per ID. Unobserved rows retain two None fields.
    """
    if type(events) is not list:
        raise ValueError("expected a list of events")
    rows = {}
    last = 0
    for index, event in enumerate(events):
        if type(event) is not dict or any(type(k) is not str for k in event):
            raise ValueError(f"invalid record at index {index}")
        op = event.get("op")
        key = event.get("id")
        tick = event.get("tick")
        if type(tick) is not int or tick < last:
            raise ValueError(f"invalid or decreasing tick at index {index}")
        last = tick
        if type(op) is not str or not _matches(key, _ID):
            raise ValueError(f"invalid operation or ID at index {index}")

        if op == "predict":
            if event.keys() != _PREDICT or key in rows:
                raise ValueError(f"invalid or duplicate prediction at index {index}")
            proposal = event["proposal"]
            if not (_matches(event["query"], _ID)
                    and _matches(event["version"], _DIGEST)
                    and _matches(event["input"], _DIGEST)
                    and (proposal is None or _matches(proposal, _ID))
                    and type(event["hold"]) is bool):
                raise ValueError(f"invalid prediction fields at index {index}")
            rows[key] = event | {"outcome": None, "observed": None}
        elif op == "observe":
            if event.keys() != _OBSERVE or not _matches(event["outcome"], _ID):
                raise ValueError(f"invalid feedback at index {index}")
            if key not in rows or rows[key]["observed"] is not None:
                raise ValueError(f"unmatched or duplicate feedback at index {index}")
            rows[key]["outcome"] = event["outcome"]
            rows[key]["observed"] = tick
        else:
            raise ValueError(f"unknown operation at index {index}")
    return list(rows.values())
