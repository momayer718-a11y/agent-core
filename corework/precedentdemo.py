"""Six synthetic decisions. The delayed comparison predates the focal choice."""

from .precedent import explain, review

PLAN = {
    "scope": {
        "order": {"A": ["a"], "B": ["b"], "C": ["c"]},
        "limits": {"A": 4, "B": 3, "C": 3},
        "primary": ["A", "B"],
        "required": ["stock", "lane", "lot", "service"],
    },
    "columns": ["stock", "lane", "lot"],
    "anchor": "a",
    "base": 2,
    "trial": 0,
    "decisions": [{"id": k, "at": 10 + i * 20} for i, k in enumerate("FGHIJK")],
}

# Local readings, actual wait, and extra downstream delay in the paired trial.
_ROWS = [
    ([0, 0, 0], 2, 1),
    ([1, 1, 0], 2, 0),
    ([1, 0, 0], 2, 0),
    ([1, 0, 5], 0, 1),
    ([0, 1, 0], 2, 0),
    ([1, 0, 5], 0, 0),
]


def _comparison(key, at, values, extra):
    conditions = {}
    events = []
    scope = PLAN["scope"]
    for arm, choice in (("left", 2), ("right", 0)):
        readings = dict(zip(PLAN["columns"], values, strict=True))
        readings["service"] = 2
        conditions[arm] = {n: {k: [v, at] for k in "abc"} for n, v in readings.items()}
        for job in "abc":
            wait = choice if job == "a" else 0
            lag = extra if job == "c" and not choice else 0
            done = at + wait + 3 + lag
            for kind, value in (
                ("arrive", at),
                ("wait", wait),
                ("send", at + wait),
                ("done", done),
                ("known", done),
            ):
                events.append(
                    {
                        "arm": arm,
                        "id": job,
                        "kind": kind,
                        "value": value,
                        "seen": at if kind == "wait" else value,
                    }
                )
    case = {"order": scope["order"], "events": sorted(events, key=lambda r: r["seen"])}
    ready = 100 if key == "I" else at + 5
    return {
        "kind": "pair",
        "id": key,
        "case": case,
        "conditions": conditions,
        "ready": ready,
        "seen": 130 if key == "H" else ready,
    }


def example():
    from copy import deepcopy

    events = []
    for decision, (values, actual, extra) in zip(PLAN["decisions"], _ROWS, strict=True):
        key, at = decision["id"], decision["at"]
        for name, v in zip(PLAN["columns"], values, strict=True):
            known = at + 4 if (key, name) == ("J", "stock") else at
            events.append(
                {
                    "id": key,
                    "kind": "cue",
                    "column": name,
                    "value": v,
                    "known": known,
                    "seen": known,
                }
            )
        events.append(
            {"id": key, "kind": "action", "value": actual, "seen": 130 if key == "J" else at}
        )
        events.append(_comparison(key, at, values, extra))
    return deepcopy({"plan": PLAN, "events": sorted(events, key=lambda r: r["seen"])})


def demo(part=None):
    case = example()
    if part == "case":
        return case
    if part == "plan":
        return case["plan"]
    if part in {"first", "late"}:
        return [e for e in case["events"] if (e["seen"] < 130) == (part == "first")]
    if part in {"timeline", "scope"}:
        pair = next(e for e in case["events"] if e["id"] == "I" and e["kind"] == "pair")
        return (
            pair["case"]
            if part == "timeline"
            else {**case["plan"]["scope"], "conditions": pair["conditions"]}
        )
    first, late = (review(case, t, focus="I") for t in (130, 131))
    if part == "json":
        return {"first": first, "late": late}
    return "\n".join(
        [
            "同一件 I，补到的是早先的 H 对照和下一件 J 的实做。",
            explain(first),
            "",
            explain(late),
            "I 的代价另算。先例一致，仍有一件下游工作变慢。",
        ]
    )
