"""Research only. Read previous clear bits under a fixed source graph.

The earlier incident had one blocked source. The new one blocks every
source. A change toggles a non-source's local problem. Predictions describe
one-step release counts. No suggested source is authorized for action.
"""

from graphlib import TopologicalSorter
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _check_ids(values, graph):
    if type(values) is not list or any(type(v) is not str or v not in graph for v in values):
        raise ValueError("invalid references")
    if len(set(values)) != len(values):
        raise ValueError("duplicate reference")


def remember(previous: dict[str, list[str]]) -> list[str]:
    """Retain exactly the IDs with no blocker at the earlier snapshot."""
    if type(previous) is not dict or not previous:
        raise ValueError("missing earlier map")
    for key, causes in previous.items():
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("ID")
        _check_ids(causes, previous)
    return sorted(key for key, causes in previous.items() if not causes)


def _cones(graph, now):
    if type(graph) is not dict or not graph or type(now) is not dict or graph.keys() != now.keys():
        raise ValueError("graph or view")
    for key, deps in graph.items():
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("ID")
        _check_ids(deps, graph)
    sources = {k for k, deps in graph.items() if not deps}
    if len(sources) < 3:
        raise ValueError("expected at least three sources")
    cones = {}
    for key in TopologicalSorter(graph).static_order():
        cones[key] = {key}
        for dep in graph[key]:
            cones[key].update(cones[dep])
        if now[key] != sorted(cones[key] & sources):
            raise ValueError("current view must have all sources blocked")
    return sorted(sources), cones


def _winners(base, wide):
    # At most one side of a pair can move outside its stable range.
    return [s for s in base if all(
        s == t or (wide[s][0] >= base[t][1] and base[s][0] >= wide[t][1])
        for t in base
    )]


def predict(graph: dict[str, list[str]], now: dict[str, list[str]],
            note: list[str] | None = None) -> dict:
    """Give gain intervals and all certifiable best choices, ties allowed.

    None withholds history. Otherwise note is the output of remember.
    Local problems may persist, or at most one may change for the robust
    variants. A valid view cannot itself establish these assumptions.
    """
    sources, cones = _cones(graph, now)
    private = {s: {v for v in graph if now[v] == [s]} for s in sources}
    current = {s: [1, len(private[s])] for s in sources}
    result = {"current": dict(bounds=current, certain=_winners(current, current))}
    if note is None:
        return result
    _check_ids(note, graph)
    clear = set(note)
    if len(set(sources) - clear) != 1 or any(not cones[v] <= clear for v in clear):
        raise ValueError("invalid prior clear set")

    fixed, wide = {}, {}
    for s in sources:
        if s not in clear:
            fixed[s] = current[s].copy()
            wide[s] = current[s].copy()
            continue
        good = private[s] & clear
        bad = private[s] - clear
        count = len(good)
        fixed[s] = [count, count]
        # New problem at x blocks every otherwise clear descendant of x.
        loss = max((sum(x in cones[v] for v in good) for x in good - {s}), default=0)
        # To improve, clear a minimal old problem. Other old problems stay.
        first = {v for v in bad if cones[v] & bad == {v}}
        gain = max((sum(cones[v] & first == {x} for v in bad) for x in first), default=0)
        wide[s] = [count - loss, count + gain]
    result["fixed"] = dict(bounds=fixed, certain=_winners(fixed, fixed))
    result["box"] = dict(bounds={s: pair.copy() for s, pair in wide.items()},
                         certain=_winners(wide, wide))
    result["joint"] = dict(bounds=wide, certain=_winners(fixed, wide))
    return result
