"""Conservative timing attribution under two declared, testable contracts.

The source of an observed take is never an authorization or a causal finding.
Unsealed slots are unconstrained and may each have an as-yet unseen return.
"""

from collections import Counter

from .chronicle import as_seen
from .commonline import stable
from .contract import fields, fingerprint, identifier, require
from .exitlag import explain_exit, inspect_exit
from .guard import advice, tick
from .meterlag import assess, explain
from .pairproof import witness
from .sourceview import render
from .support import support
from .travel import links
from .unseen import openings

MAX_EVENTS = 4096
MAX_TAKES = 128
MAX_RETURNS = 512
MAX_LINES = 16
VERSION = "trace-1"


def validate(windows):
    require(type(windows) is dict and 0 < len(windows) <= MAX_LINES, "need 1..16 sources")
    for k, bounds in windows.items():
        identifier(k)
        require(type(bounds) is list and len(bounds) == 2, "expected [minimum, maximum]")
        require(tick(bounds[0]) <= tick(bounds[1]), "invalid delay interval")
    return fingerprint([VERSION, windows])


def _view(events, before, windows):
    tick(before)
    require(type(events) is list and len(events) <= MAX_EVENTS, "expected at most 4096 events")
    view = as_seen(events, before)
    for row in events:
        if "source" in row:
            require(row["source"] in windows, "event refers to an undeclared source")
    require(len(view["takes"]) <= MAX_TAKES, "too many visible takes")
    require(len(view["releases"]) <= MAX_RETURNS, "too many visible returns")
    return view


def _augment(visible, windows, pending):
    choices = links(visible["takes"], visible["releases"], windows)
    sources = {r: src for r, (src, _) in visible["releases"].items()}
    # Generate private return IDs disjoint from *all* observed returns. These are
    # internal graph vertices, never receipts and never exposed to the caller.
    gaps = {}
    counter = 0
    for q in sorted(choices):
        for kind in ("waiting", "late"):
            for src in pending[kind][q]:
                while f"future-{counter}" in sources or f"future-{counter}" in choices:
                    counter += 1
                key = f"future-{counter}"
                counter += 1
                choices[q].append(key)
                sources[key] = src
                gaps[key] = kind
    return choices, sources, gaps


def _proof(pairs, options, sources, gaps):
    require(
        type(pairs) is dict
        and pairs.keys() == options.keys()
        and len(set(pairs.values())) == len(options)
        and all(r in options[q] for q, r in pairs.items()),
        "invalid matching witness",
    )
    return {
        q: {
            "source": sources[r],
            "release": None if r in gaps else r,
            "basis": gaps.get(r, "observed"),
        }
        for q, r in sorted(pairs.items())
    }


def _shortage(subset, options, sources):
    neighbors = {x for q in subset for x in options[q]}
    require(
        subset and len(neighbors) < len(set(subset)) == len(subset),
        "invalid shortage certificate",
    )
    return {
        "takes": sorted(subset),
        "required": len(subset),
        "available": len(neighbors),
        "by_source": dict(sorted(Counter(sources[k] for k in neighbors).items())),
    }


def _state(names, complete, empty=False):
    if empty:
        return "empty"
    if not names:
        return "conflict"
    if not complete:
        return "incomplete"
    return "unique" if len(names) == 1 else "multiple"


def _stable(visible, windows, options, sources, gaps, complete):
    if not visible["takes"]:
        return {"state": "empty", "sources": [], "examples": {}, "rejected": {}}
    solutions = stable(visible["takes"], visible["releases"], windows, visible["through"])
    rejected, examples = {}, {}
    for src, pairs in sorted(solutions.items()):
        restricted = {q: [k for k in rs if sources[k] == src] for q, rs in options.items()}
        if pairs is None:
            check = support(restricted)
            require(check["one"] is None, "fixed-source check disagrees")
            rejected[src] = _shortage(check["shortage"], restricted, sources)
            continue
        explicit = {}
        for q, r in pairs.items():
            if r is None:
                r = next((k for k in restricted[q] if k in gaps), None)
            require(r is not None and sources[r] == src, "invalid open slot")
            explicit[q] = r
        examples[src] = _proof(explicit, restricted, sources, gaps)
    names = sorted(examples)
    return {
        "state": _state(names, complete),
        "sources": names,
        "examples": examples,
        "rejected": rejected,
    }


def _mixed(options, sources, gaps, complete, focus):
    matched = support(options)
    possible = matched["possible"]
    feasible = matched["one"] is not None
    rows = {}
    for q, edges in sorted(possible.items()):
        names = sorted({sources[x] for x in edges})
        rows[q] = {
            "state": _state(names, complete),
            "sources": names,
            "releases": sorted(k for k in edges if k not in gaps),
            "unseen": sorted(sources[k] for k in edges if k in gaps),
        }
    alternatives = {}
    if focus is not None:
        require(identifier(focus) in options, "focus must name a visible take")
        # The first matching alone does not establish uniqueness. Give a full
        # independent witness for every supported source of the requested item.
        for src in rows[focus]["sources"]:
            allowed = [k for k in options[focus] if sources[k] == src]
            pick = witness(options, focus, allowed)
            require(pick is not None and pick[focus] in allowed, "alternate witness missing")
            alternatives[src] = _proof(pick, options, sources, gaps)
    if feasible:
        example = _proof(matched["one"], options, sources, gaps)
        shortage = None
    else:
        example = None
        shortage = _shortage(matched["shortage"], options, sources)
    return {
        "feasible": feasible,
        "items": rows,
        "one": example,
        "shortage": shortage,
        "focus": focus,
        "alternatives": alternatives,
    }


def trace(case, before, *, focus=None, max_lag=None, exit_lag=None):
    """Rebuild all explanations for an as-of prefix. All intervals are inclusive."""
    fields(case, "windows", "events")
    windows = case["windows"]
    version = validate(windows)
    view = _view(case["events"], before, windows)
    pending = openings(view["takes"], windows, view["through"], before)
    closed = view["take_through"] == before - 1
    complete = closed and not any(any(part.values()) for part in pending.values())
    options, sources, gaps = _augment(view, windows, pending)
    fixed = _stable(view, windows, options, sources, gaps, complete)
    mixed = _mixed(options, sources, gaps, complete, focus)
    require(
        all(set(fixed["sources"]) <= set(item["sources"]) for item in mixed["items"].values()),
        "inconsistent source sets",
    )
    result = advice(
        schema=VERSION,
        version=version,
        before=before,
        evidence=fingerprint([version, before, view]),
        visible=view,
        take_closed=closed,
        complete=complete,
        open=pending,
        fixed=fixed,
        mixed=mixed,
        causal_proof=False,
    )
    if max_lag is not None:
        check = assess(view, windows, fixed, closed, max_lag)
        check["state"] = _state(check["sources"], check["complete"], not view["takes"])
        check["survives"] = fixed["state"] == check["state"] == "unique"
        result["lag_check"] = check
    if exit_lag is not None:
        joint = inspect_exit(
            view, windows, closed, max_lag if max_lag is not None else 0, exit_lag
        )
        joint["state"] = _state(joint["sources"], joint["complete"], not view["takes"])
        joint["survives"] = fixed["state"] == joint["state"] == "unique"
        prior = result.get("lag_check", fixed)["sources"]
        require(
            set(prior)
            == {s for s, item in joint["by_source"].items() if item["min_exit_wait"] == 0},
            "exit check disagrees at zero",
        )
        result["exit_check"] = joint
    return result


def describe(result):
    """One display row per hypothesis or take. Keep scopes explicit."""
    reason = {
        "empty": "尚未看见取用，不能指认来源。",
        "incomplete": "取用或返还记录未齐。保留仍可能补来的记录。",
        "conflict": "即使允许补齐未到记录，也无法为每次取用分配不同的返还。",
        "unique": "给定时间界及独占约定，所有可行分配都指向同一来源。",
        "multiple": "仍有多种可行的返还分配，不应擅自选定来源。",
    }

    def row(key, values):
        tag = values["state"]
        return {"id": key, "state": tag, "sources": values["sources"], "reason": reason[tag]}

    fixed = result["fixed"]
    intro = f"第 {result['before']} 拍之前，取用 {len(result['visible']['takes'])} 次，返还 {len(result['visible']['releases'])} 次。"
    text = [intro, "整批假定来自同一条线", render([row("batch", fixed)])]
    for src, note in fixed["rejected"].items():
        text.append(
            f"排除 {src}　{note['required']} 次取用只有 {note['available']} 个可用返还。"
        )
    items = result["mixed"]["items"]
    if items:
        text.extend(["各次取用可来自不同的线", render([row(k, v) for k, v in items.items()])])
    shortage = result["mixed"]["shortage"]
    if shortage:
        text.append(
            f"即使允许换线，{shortage['required']} 次取用也只有 {shortage['available']} 个可用返还。"
        )
    focus = result["mixed"]["focus"]
    if focus is not None:
        for src, pairs in result["mixed"]["alternatives"].items():
            line = "，".join(
                f"{q} ← {p['source']} 的 {p['release'] or '未见返还'}" for q, p in pairs.items()
            )
            text.append(f"若 {focus} 来自 {src}，一组相容分配为 {line}。")
    if not result["take_closed"]:
        text.append("尚未确认截止前的取用已收齐。")
    for key, label in (("waiting", "返还期限未过"), ("late", "期限已过，仍待收齐")):
        pending = result["open"][key]
        if any(pending.values()):
            text.append(
                label
                + "　"
                + "，".join(
                    f"{q}（{'、'.join(names)}）" for q, names in pending.items() if names
                )
            )
    if "lag_check" in result:
        text.extend(explain(result["lag_check"]))
    if "exit_check" in result:
        text.extend(explain_exit(result["exit_check"]))
    return "\n".join(text)
