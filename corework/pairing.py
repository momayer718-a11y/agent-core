"""Compare declared inputs as seen before a cut, then audit a paired workload.

The data supplier chooses the exogenous factors and attests their coverage.
The checker never derives missing factors from the downstream completion order.
"""

from .balance import ARMS, LAST, balance, describe
from .contract import fields, fingerprint, identifier, require
from .guard import advice, tick

VERSION = "core.paired-conditions.1"


def _mapping(obj):
    require(type(obj) is dict and all(type(k) is str for k in obj), "plain object required")


def _read_arm(name, data, needed, before):
    _mapping(data)
    fields(data, "capacity", "jobs", "ready", "events", "conditions")
    source = {k: data[k] for k in ("capacity", "jobs", "ready", "events")}
    # Validate every receipt, including the still-invisible tail, in isolation.
    view = balance(source, before)
    require(
        all(row["arm"] == name for row in source["events"]), "receipt belongs to another arm"
    )
    factors = data["conditions"]
    _mapping(factors)
    require(factors.keys() <= needed, "undeclared factor")
    known = {}
    for code in sorted(needed):
        column = factors.get(code, {})
        _mapping(column)
        require(column.keys() <= source["jobs"].keys(), "unknown job in conditions")
        known[code] = visible = {}
        for job, point in column.items():
            if point is None:
                continue
            require(type(point) is list and len(point) == 2, "expected [value, seen] or null")
            value, seen = map(tick, point)
            require(seen < LAST, "unreachable receipt for condition")
            if seen < before:
                visible[job] = [value, seen]
    return known, view["evidence"]


def _required(data):
    _mapping(data)
    fields(data, "required", *ARMS)
    requested = data["required"]
    require(type(requested) is list and 1 <= len(requested) <= 16, "need 1..16 factor names")
    require(all(type(k) is str for k in requested), "invalid factor name")
    needed = set(map(identifier, requested))
    require(len(needed) == len(requested), "duplicate factor name")
    return needed


def pair_balance(data, before, *, focus=None):
    """Match two independently supplied manifests and all required readings.

    A complete match permits cost accounting only. It does not verify that a
    particular outcome is feasible or caused by the specified conditions.
    """
    tick(before)
    needed = _required(data)
    readings = {name: _read_arm(name, data[name], needed, before) for name in ARMS}
    base, trial = data["base"], data["trial"]
    if focus is not None:
        require(type(focus) is str and identifier(focus) in base["jobs"], "unknown focus")
    common = set(base["jobs"]) & set(trial["jobs"])
    mismatch = [k for k in ("capacity", "jobs", "ready") if base[k] != trial[k]]
    missing = conflicts = compared = 0
    gap = difference = None
    for name in sorted(needed):
        for job in sorted(common):
            one, two = (readings[arm][0][name].get(job) for arm in ARMS)
            if one is None or two is None:
                missing += 1
                if gap is None:
                    gap = dict(
                        factor=name,
                        job=job,
                        arms=[a for a, p in zip(ARMS, (one, two), strict=True) if p is None],
                    )
            else:
                compared += 1
                if one[0] != two[0]:
                    conflicts += 1
                    if difference is None:
                        difference = dict(factor=name, job=job, base=one[0], trial=two[0])
    if mismatch or conflicts:
        state = "different"
    elif missing:
        state = "unknown"
    else:
        state = "matched"
    view = None
    if state == "matched":
        events = sorted(base["events"] + trial["events"], key=lambda row: row["seen"])
        case = {k: base[k] for k in ("capacity", "jobs", "ready")}
        view = balance(dict(case, events=events), before, focus=focus)
    return advice(
        pairing=state,
        before=before,
        required=sorted(needed),
        common_jobs=len(common),
        manifest_differences=mismatch,
        compared=compared,
        unknown=missing,
        different=conflicts,
        first_unknown=gap,
        first_difference=difference,
        evidence=fingerprint([VERSION, before, sorted(needed), readings]),
        view=view,
    )


def describe_pair(report):
    state = report["pairing"]
    title = {"unknown": "工况缺证", "different": "工况或清单不一致", "matched": "所列工况相同"}[
        state
    ]
    lines = [
        f"{title}　已比较 {report['compared']} 项　不同 {report['different']} 项　缺证 {report['unknown']} 项",
        "只核对双方声明的条件，不能证明已覆盖全部外因。",
    ]
    keys = report["manifest_differences"]
    if keys:
        lines.append("清单差异　" + "、".join(keys))
    first = report["first_difference"]
    if first:
        lines.append(
            f"首个不同项　{first['job']} / {first['factor']}　原组 {first['base']}　试行 {first['trial']}"
        )
    gap = report["first_unknown"]
    if gap:
        lines.append(f"首个缺证项　{gap['job']} / {gap['factor']}　缺 {', '.join(gap['arms'])}")
    if state == "matched":
        lines.append(describe(report["view"]))
    else:
        lines.append("暂不能比较得失。仅供核对，不授权执行。")
    return "\n".join(lines)


def _manifest(row):
    return [row["capacity"], row["jobs"], row["ready"]]


def rejoin_balance(data, before):
    """Recover comparison groups without using benefits to choose a pairing.

    Unread conditions put the entire corresponding workload on hold. Duplicate
    reference rows may stand in for each other only when the visible baseline
    receipts match. This does not infer a unique run identity.
    """
    tick(before)
    needed = _required(data)
    require(
        all(type(data[name]) is list and len(data[name]) <= 1024 for name in ARMS),
        "expected at most 1024 runs per side",
    )
    require(data["base"] or data["trial"], "empty batch")
    buckets = {}
    evidence = {k: [] for k in ARMS}
    unresolved = set()
    records = 0
    for name in ARMS:
        for position, source in enumerate(data[name]):
            visible, token = _read_arm(name, source, needed, before)
            evidence[name].append([visible, token])
            records += len(source["jobs"])
            require(records <= 65536, "at most 65536 work items in the batch")
            workload = fingerprint(_manifest(source))
            if any(len(col) < len(source["jobs"]) for col in visible.values()):
                unresolved.add(workload)
            # Only externally supplied inputs form partitions. The completion
            # receipts never choose which baseline a trial is compared with.
            sig = fingerprint(
                {n: {k: v[0] for k, v in col.items()} for n, col in visible.items()}
            )
            pair = buckets.setdefault(workload, {}).setdefault(sig, {"base": [], "trial": []})
            pair[name].append(position)
    summary = dict(
        base=len(data["base"]),
        trial=len(data["trial"]),
        unique=0,
        equivalent=0,
        compared=0,
        unresolved_base=0,
        unresolved_trial=0,
        complete=0,
        incomplete=0,
        over_capacity=0,
        joint=0,
        clean_joint=0,
        harmed=0,
        net=0,
    )
    groups = []
    for work, parts in sorted(buckets.items()):
        if work in unresolved:
            combined = {
                name: sorted(i for lines in parts.values() for i in lines[name])
                for name in ARMS
            }
            parts = {"unknown": combined}
        for signature, indices in sorted(parts.items()):
            base, trial = indices["base"], indices["trial"]
            if signature == "unknown":
                state = "unknown"
            elif len(base) != len(trial):
                state = "unbalanced"
            elif len(base) == 1:
                state = "unique"
            else:
                receipts = {
                    fingerprint(
                        sorted(
                            (
                                event
                                for event in data["base"][i]["events"]
                                if event["seen"] < before
                            ),
                            key=lambda x: (x["seen"], x["id"]),
                        )
                    )
                    for i in base
                }
                state = "ambiguous" if len(receipts) != 1 else "equivalent"
            group = dict(state=state, **indices, results=[])
            groups.append(group)
            if state not in ("unique", "equivalent"):
                summary["unresolved_base"] += len(base)
                summary["unresolved_trial"] += len(trial)
                continue
            summary[state] += len(trial)
            # Consume each copy exactly once. Equivalence was established before
            # this loop. The report never invents a one-to-one origin for a copy.
            for left, right in zip(base, trial, strict=True):
                comparison = pair_balance(
                    {
                        "required": sorted(needed),
                        "base": data["base"][left],
                        "trial": data["trial"][right],
                    },
                    before,
                )
                require(comparison["pairing"] == "matched", "inconsistent partition")
                view = comparison["view"]
                verdict = view["verdict"]
                group["results"].append(dict(trial=right, state=view["state"], verdict=verdict))
                summary["compared"] += 1
                summary[view["state"]] += 1
                if verdict is not None:
                    summary["joint"] += int(verdict["joint"])
                    summary["clean_joint"] += int(verdict["clean_joint"])
                    summary["harmed"] += int(bool(verdict["harmed"]))
                    summary["net"] += verdict["net"]
    return advice(
        before=before,
        required=sorted(needed),
        groups=groups,
        summary=summary,
        evidence=fingerprint([VERSION, "batch", before, sorted(needed), evidence]),
    )


def describe_batch(result):
    s = result["summary"]
    return "\n".join(
        [
            f"原组 {s['base']} 份　试行 {s['trial']} 份　按所列条件可配 {s['compared']} 份",
            f"单一匹配 {s['unique']}　原组凭据等价 {s['equivalent']}　不能据此确认唯一身份。",
            f"待配原组 {s['unresolved_base']}　待配试行 {s['unresolved_trial']}　配对后凭据未齐 {s['incomplete']}　超容 {s['over_capacity']}",
            f"仅统计可判的 {s['complete']} 份　双方改善 {s['joint']}　其中逐件无损 {s['clean_joint']}　有受损方 {s['harmed']}　合计节省 {s['net']} 拍",
            "按提供的外部条件分组。只供核对，不授权执行。",
        ]
    )
