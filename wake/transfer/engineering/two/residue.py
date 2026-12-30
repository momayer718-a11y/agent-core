"""Exact partial-observation replay for a closed deterministic state table."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_Model = dict[str, dict[str, list[str]]]


def _name(value: object) -> str:
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("expected an ASCII identifier of length 1 to 64")
    return value


def _pair(value: object) -> list:
    if type(value) is not list or len(value) != 2:
        raise ValueError("expected a list of length two")
    return value


def _requests(model: _Model) -> set[str]:
    if type(model) is not dict or not model:
        raise ValueError("model must be a nonempty object")
    keys: set[str] = set()
    for state, row in model.items():
        _name(state)
        if type(row) is not dict or not row:
            raise ValueError("each state needs a nonempty request table")
        if not keys:
            keys = set(row)
        elif row.keys() != keys:
            raise ValueError("request sets must agree across states")
        for request, edge in row.items():
            _name(request)
            output, target = _pair(edge)
            _name(output)
            if _name(target) not in model:
                raise ValueError("transition to an unknown state")
    return keys


def predict(
    model: _Model,
    starts: list[str],
    history: list[list[str | None]],
    query: str,
) -> dict[str, list[str]]:
    """Return all possible states after history and all replies to query.

    Each observed [request, reply] consumes one transition, even [None, None].
    A valid but impossible reply yields two empty lists. Invalid structure,
    initial states or requests raise ValueError, including after a contradiction.
    The query is read-only. A single reply need not identify a single state.
    """
    requests = _requests(model)
    if _name(query) not in requests:
        raise ValueError("unknown query")
    if type(starts) is not list or not starts:
        raise ValueError("starts must be a nonempty list")
    states = {_name(s) for s in starts}
    if len(states) != len(starts) or not states.issubset(model):
        raise ValueError("duplicate or unknown initial state")
    if type(history) is not list:
        raise ValueError("history must be a list")

    for entry in history:
        request, reply = _pair(entry)
        if request is not None and _name(request) not in requests:
            raise ValueError("unknown request in history")
        if reply is not None:
            _name(reply)
        possible = requests if request is None else (request,)
        following = set()
        for state in states:
            row = model[state]
            for key in possible:
                output, target = row[key]
                if reply is None or output == reply:
                    following.add(target)
        states = following

    outputs = {model[state][query][0] for state in states}
    return {"states": sorted(states), "outputs": sorted(outputs)}
