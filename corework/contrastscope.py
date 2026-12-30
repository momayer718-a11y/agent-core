"""Optional complete-cohort cost review for the two existing timeline readers."""

from .contract import digest, fields, fingerprint, identifier, require
from .contrast import ARMS, END, contrast, validate
from .guard import advice, tick

VERSION = "contrast-scope-1"


def _mapping(value):
    require(type(value) is dict and all(type(k) is str for k in value), "plain object required")


def _names(value, maximum):
    require(type(value) is list and 1 <= len(value) <= maximum, "invalid list size")
    require(all(type(v) is str for v in value), "invalid name")
    result = set(map(identifier, value))
    require(len(result) == len(value), "duplicate name")
    return sorted(result)


def _spec(scope, before):
    _mapping(scope)
    fields(scope, "order", "primary", "limits", "required", "conditions")
    order = scope["order"]
    names = validate({"order": order})
    primary = _names(scope["primary"], len(order))
    require(set(primary) <= order.keys(), "unknown primary side")
    limits = scope["limits"]
    _mapping(limits)
    require(limits.keys() == order.keys(), "each side needs one duration limit")
    for limit in limits.values():
        tick(limit)
    required = _names(scope["required"], 16)
    readings = scope["conditions"]
    _mapping(readings)
    fields(readings, *ARMS)
    visible = {}
    for arm in ARMS:
        table = readings[arm]
        _mapping(table)
        require(table.keys() <= set(required), "unexpected factor")
        visible[arm] = {}
        for factor in required:
            column = table.get(factor, {})
            _mapping(column)
            require(column.keys() <= names.keys(), "undeclared job in factor")
            found = {}
            for key, pair in column.items():
                if pair is None:
                    continue
                require(type(pair) is list and len(pair) == 2, "expected [value, seen] or null")
                value, seen = map(tick, pair)
                require(seen < END, "unreachable factor receipt")
                if seen < before:
                    found[key] = [value, seen]
            visible[arm][factor] = found
    return {"order": order, "primary": primary, "limits": limits, "required": required}, visible


def _conditions(needed, jobs, data):
    gaps = conflicts = compared = 0
    missing = different = None
    for factor in needed:
        for name in jobs:
            values = [data[a][factor].get(name) for a in ARMS]
            if None in values:
                gaps += 1
                if missing is None:
                    missing = {
                        "factor": factor,
                        "id": name,
                        "arms": [arm for arm, r in zip(ARMS, values, strict=True) if r is None],
                    }
            else:
                compared += 1
                if values[0][0] != values[1][0]:
                    conflicts += 1
                    if different is None:
                        different = {
                            "factor": factor,
                            "id": name,
                            "left": values[0],
                            "right": values[1],
                        }
    return {
        "compared": compared,
        "unknown": gaps,
        "different": conflicts,
        "first_unknown": missing,
        "first_difference": different,
    }


def declare(scope):
    """Pin the expected cohort, group, limits and required factors before either run."""
    plan, _ = _spec(scope, 0)
    return advice(schema=VERSION, scope_id=fingerprint([VERSION, plan]), plan=plan)


def _line(result, limit):
    return [
        result["total"][-1],
        result["worst"],
        sum(t[-1] > limit for t in result["jobs"].values()),
    ]


def _account(sides, plan):
    details = {}
    for name, entry in sides.items():
        costs = entry["costs"]
        limit = plan["limits"][name]

        left, right = (_line(costs[arm], limit) for arm in ARMS)
        change = [r - l for l, r in zip(left, right, strict=True)]
        details[name] = {
            "left": left,
            "right": right,
            "change": change,
            "harmed": max(change) > 0,
            "slower": costs["slower_right"],
            "faster": costs["faster_right"],
        }

    def group(names):
        if not names:
            return None
        return {
            "sides": names,
            "change": sum(details[k]["change"][0] for k in names),
            "harmed": [k for k in names if details[k]["harmed"]],
            "slower": [item for k in names for item in details[k]["slower"]],
        }

    return {
        "by_side": details,
        "primary": group(plan["primary"]),
        "others": group(sorted(sides.keys() - set(plan["primary"]))),
        "all": group(sorted(sides)),
    }


def _review(view, scope, expect=None):
    """Private helper. Only pass a fresh in-process contrast or validated journal replay."""
    require(view is not None, "no recorded timeline cut")
    plan, data = _spec(scope, view["before"])
    mark = fingerprint([VERSION, plan])
    if expect is not None:
        require(type(expect) is str and digest(expect) == mark, "wrong scope fingerprint")
    wanted = plan["order"]
    sides = view["sides"]
    actual = {s: [r["id"] for r in entry["rows"]] for s, entry in sides.items()}
    missing = sorted(wanted.keys() - actual.keys())
    extra = sorted(actual.keys() - wanted.keys())
    changed = sorted(k for k in wanted.keys() & actual.keys() if wanted[k] != actual[k])
    arrivals = [
        r["id"]
        for entry in sides.values()
        for r in entry["rows"]
        if None not in r["at"] and r["at"][0] != r["at"][1]
    ]
    jobs = [key for side in sorted(wanted) for key in wanted[side]]
    checks = _conditions(plan["required"], jobs, data)
    if missing or extra or changed or arrivals or checks["different"]:
        state = "different"
    elif checks["unknown"]:
        state = "unknown"
    elif not view["complete"]:
        state = "incomplete"
    else:
        state = "matched"
    return advice(
        schema=VERSION,
        before=view["before"],
        state=state,
        scope_id=mark,
        required=plan["required"],
        limits=plan["limits"],
        primary=plan["primary"],
        timeline=view["evidence"],
        evidence=fingerprint([VERSION, mark, view["evidence"], data]),
        missing_sides=missing,
        extra_sides=extra,
        changed_order=changed,
        different_arrivals=arrivals,
        conditions=checks,
        outstanding=view["expected"] - view["received"],
        summary=_account(sides, plan) if state == "matched" else None,
        view=view if state == "matched" else None,
    )


def compare_scope(case, scope, before, *, expect=None, focus=None):
    """Withhold cost comparisons when the declared cohort cannot be checked in full."""
    return _review(contrast(case, before, focus=focus), scope, expect)


def explain_scope(report):
    labels = {
        "different": "工作范围、到达或条件不一致",
        "unknown": "外部条件未收齐",
        "incomplete": "时间线凭据未收齐",
        "matched": "声明范围已收齐，所列条件一致",
    }
    result = [
        f"截止第 {report['before']} 拍前，{labels[report['state']]}。",
        "范围指纹 " + report["scope_id"],
    ]
    for k, label in (
        ("missing_sides", "缺少一方"),
        ("extra_sides", "多出一方"),
        ("changed_order", "工作或次序不同"),
        ("different_arrivals", "原始到达不同"),
    ):
        if report[k]:
            result.append(label + "　" + "、".join(report[k]))
    for k, label in (("first_difference", "首个不一致条件"), ("first_unknown", "首个缺证条件")):
        x = report["conditions"][k]
        if x:
            result.append(f"{label}　{x['id']} / {x['factor']}")
    if report["summary"] is None:
        result.append(
            f"尚缺 {report['outstanding']} 条时间凭据，{report['conditions']['unknown']} 个条件格未齐。暂不合计。"
        )
    else:
        v = report["summary"]
        result.append("按原始到达计。以下变化均为右边减左边，正数表示增加。")
        for k, t in v["by_side"].items():
            total, worst, late = t["change"]
            result.append(
                f"{k}　总耗时 {total:+d} 拍，最慢 {worst:+d} 拍，超时 {late:+d} 件，逐件变慢 {len(t['slower'])} 件。"
            )
        for k, label in (("primary", "关注各方"), ("others", "其余各方"), ("all", "全部")):
            row = v[k]
            if row is None:
                result.append("范围内没有列出其他方。")
                continue
            names = "、".join(row["sides"])
            harmed = "、".join(row["harmed"])
            note = (
                "总量、最慢或超时增加的有 " + harmed
                if harmed
                else "各方总量、最慢和超时均未增加"
            )
            result.append(f"{label}（{names}）合计 {row['change']:+d} 拍，{note}。")
    result.append("只覆盖已声明的各方和条件，不能证明因果，不授权执行。")
    return "\n".join(result)


def example():
    """A takes the earlier slot and delays C. The unrelated B is unchanged."""
    order = {"A": ["a"], "B": ["b"], "C": ["c"]}
    events = []
    for arm, w in (("left", 2), ("right", 0)):
        for key, a, wait, d in [("a", 0, w, w + 3), ("b", 8, 0, 9), ("c", 0, 0, 1 if w else 4)]:
            for kind, value in (
                ("arrive", a),
                ("wait", wait),
                ("send", a + wait),
                ("done", d),
                ("known", d),
            ):
                events.append(
                    {
                        "arm": arm,
                        "id": key,
                        "kind": kind,
                        "value": value,
                        "seen": a if kind == "wait" else value,
                    }
                )
    facts = {
        arm: {
            "service": {k: [value, 0] for k, value in (("a", 3), ("b", 1), ("c", 1))},
            "rank": {k: [i, 0] for i, k in enumerate("abc")},
        }
        for arm in ARMS
    }
    return {"order": order, "events": sorted(events, key=lambda e: e["seen"])}, {
        "order": {k: [k.lower()] for k in order},
        "primary": ["A", "B"],
        "limits": {"A": 5, "B": 1, "C": 2},
        "required": ["service", "rank"],
        "conditions": facts,
    }
