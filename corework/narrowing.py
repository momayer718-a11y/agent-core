"""Summarize a decreasing sequence of fixed-source candidate sets."""

import re

__all__ = ["history"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = {"before", "sources"}
_MAX_TICK = 2**63 - 1


def history(frames: list[dict]) -> dict:
    """Return the first singleton, first contradiction, and all later removals.

    The first row is a baseline, even if it is empty. Once the last candidate
    disappears, its earlier singleton claim stays in the result for review.
    Invalid input raises ValueError. No observation confers authority.
    """
    if type(frames) is not list or not frames:
        raise ValueError("expected a nonempty list of frames")
    previous = None
    last = -1
    first = source = lost = None
    drops = []
    for index, row in enumerate(frames):
        if (type(row) is not dict or row.keys() != _FIELDS
                or any(type(key) is not str for key in row)):
            raise ValueError(f"invalid fields at frame {index}")
        before = row["before"]
        if type(before) is not int or not last < before <= _MAX_TICK:
            raise ValueError(f"invalid or nonincreasing time at frame {index}")
        entries = row["sources"]
        if type(entries) is not list:
            raise ValueError(f"expected a list of sources at frame {index}")
        current = set()
        for item in entries:
            if type(item) is not str or _ID.fullmatch(item) is None or item in current:
                raise ValueError(f"invalid or duplicate source at frame {index}")
            current.add(item)
        if previous is not None:
            if not current <= previous:
                raise ValueError(f"candidate added at frame {index}")
            if len(current) < len(previous):
                drops.append({"before": before, "removed": sorted(previous - current)})
        if first is None and len(current) == 1:
            first = before
            source = next(iter(current))
        if lost is None and not current:
            lost = before
        previous = current
        last = before
    return {"first": first, "source": source, "lost": lost,
            "remaining": sorted(previous), "drops": drops}
