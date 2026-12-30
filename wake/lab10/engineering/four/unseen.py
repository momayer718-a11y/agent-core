"""Which source windows could still add a release? No matching or I/O."""

from bisect import bisect_right
import re


_MAX = (1 << 63) - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _check_id(value: object) -> None:
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid ID")


def _check_tick(value: object) -> None:
    if type(value) is not int or not 0 <= value <= _MAX:
        raise ValueError("invalid tick or delay")


def openings(
    takes: dict[str, int],
    windows: dict[str, list[int]],
    through: dict[str, int],
    before: int,
) -> dict[str, dict[str, list[str]]]:
    """Classify each unclosed (take, source) pair at the start of a tick.

    Both window endpoints and the last complete tick are inclusive. Only
    takes and completeness declarations strictly before this snapshot are
    valid. Waiting has priority when the last possible tick has not passed.
    Late means that it has passed without a sufficient declaration. Neither
    class says whether a matching release exists or a source was causal.
    """
    _check_tick(before)
    if type(takes) is not dict or type(windows) is not dict or type(through) is not dict:
        raise ValueError("expected three mappings")
    if not windows:
        raise ValueError("missing windows")

    latest = -1
    for name, tick in takes.items():
        _check_id(name)
        _check_tick(tick)
        if tick >= before:
            raise ValueError("take outside snapshot")
        latest = max(latest, tick)

    for source, span in windows.items():
        _check_id(source)
        if type(span) is not list or len(span) != 2:
            raise ValueError("expected two delay endpoints")
        low, high = span
        _check_tick(low)
        _check_tick(high)
        if low > high:
            raise ValueError("reversed window")
        if latest > _MAX - high:
            raise ValueError("window end overflow")

    for source, last in through.items():
        _check_id(source)
        _check_tick(last)
        if source not in windows or last >= before:
            raise ValueError("invalid completeness declaration")

    ids = sorted(takes)
    waiting = {name: [] for name in ids}
    late = {name: [] for name in ids}
    ordered = sorted(ids, key=takes.__getitem__)
    ticks = [takes[name] for name in ordered]
    for source in sorted(windows):
        high = windows[source][1]
        # All pairs with take <= last_complete - high are already closed.
        start = bisect_right(ticks, through.get(source, -1) - high)
        for i in range(start, len(ticks)):
            target = waiting if ticks[i] + high >= before else late
            target[ordered[i]].append(source)
    return {"waiting": waiting, "late": late}
