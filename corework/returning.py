"""Optional persistence of a scalar warning across pre-request observations."""

from copy import deepcopy
from itertools import pairwise

from .contract import require
from .guard import Guard, tick


def _levels(samples, key):
    numbers = [frame["values"][key] for frame in samples]
    changes = [(b > a, b) for a, b in pairwise(numbers) if a != b]
    if any(a[0] == b[0] for a, b in pairwise(changes)):
        return None
    up = [x for rising, x in changes if rising]
    down = [x for rising, x in changes if not rising]
    if min(len(up), len(down)) < 3 or min(up) <= max(down):
        return None
    return {
        "low": min(numbers),
        "high": max(numbers),
        "rise_to": min(up),
        "fall_to": max(down),
        "rises": len(up),
        "falls": len(down),
    }


class ReturnGuard:
    """One episode, one call per prepared frame, in increasing clock order.

    Use all records received so far or an equivalent as-of projection on each
    call. Only new prepared observations change memory. Past frames are final.
    """

    def __init__(self, reference):
        self._base = Guard(reference)
        info = self._base.info
        require(info["method"] == "observed", "confirmed return requires an observed grouping")
        self._mapping = info["groups"]
        self._levels = {}
        for keys in self._mapping.values():
            for k in keys:
                levels = _levels(reference["samples"], k)
                if levels is not None:
                    self._levels[k] = levels
        self._waiting = {}
        self._last = -1

    @property
    def info(self):
        return {**self._base.info, "return_levels": deepcopy(self._levels)}

    def scan(self, records, before, *, extra=(), stopped=()):
        require(tick(before) > self._last, "expected the next frame")
        frame = self._base.scan(records, before, extra=extra, stopped=stopped)
        waiting = self._waiting.copy()
        latest = frame["latest"]
        # Never release on a missing, mixed-time or expired observation.
        for row in frame["rows"]:
            q = row["query"]
            if q not in self._mapping or frame["details"].get(q, {}).get("kind") not in (
                None,
                "outside",
            ):
                continue
            active = []
            for k in self._mapping[q]:
                if k not in self._levels:
                    continue
                level = self._levels[k]
                reading = latest[k]
                value = reading["value"]
                old = waiting.get(k)
                if old and (
                    (old["side"] == "low" and value >= level["rise_to"])
                    or (old["side"] == "high" and value <= level["fall_to"])
                ):
                    del waiting[k]
                if k not in waiting and not level["low"] <= value <= level["high"]:
                    side = "low" if value < level["low"] else "high"
                    waiting[k] = {
                        "query": q,
                        "since": before,
                        "tick": reading["tick"],
                        "value": value,
                        "side": side,
                        "threshold": level["rise_to" if side == "low" else "fall_to"],
                    }
                if k in waiting:
                    active.append(k)
            if active and row["state"] == "pass":
                row.update(
                    state="hold",
                    signals=sorted(active),
                    reason="读数已进常态范围，但还没有回到以往反向变化会到的位置。",
                )
                frame["causes"][q] = [q]
                frame["details"][q] = {"kind": "return_pending", "signals": sorted(active)}
        self._last = before
        self._waiting = waiting
        frame["waiting_for_return"] = deepcopy(waiting)
        return frame
