"""Retrospective checks on one-off departures from a declared routine.

Only earlier, finished comparisons enter the classifier. Their two raw
timelines are distinct from receipts proving which action actually happened.
"""

from collections import Counter
from copy import deepcopy

from .casebill import cost
from .casebrief import render
from .casepool import pool
from .contract import digest, fields, fingerprint, identifier, require
from .contrast import END, validate
from .contrastscope import compare_scope, declare
from .guard import advice, tick
from .habitspan import spans
from .localcue import project
from .maskvote import votes
from .peermatch import compare
from .splitsets import minimal

VERSION = "precedent-1"
MAX_DECISIONS = 128
MAX_WORK = 1024


def _name(value):
    require(type(value) is str, "expected a plain name")
    return identifier(value)


def _object(value):
    require(type(value) is dict and all(type(k) is str for k in value), "expected an object")


def plan_id(plan):
    """Validate and bind every decision, cost scope, candidate column and action."""
    _object(plan)
    fields(plan, "scope", "columns", "decisions", "anchor", "base", "trial")
    scope = plan["scope"]
    _object(scope)
    fields(scope, "order", "limits", "primary", "required")
    declare({**scope, "conditions": {"left": {}, "right": {}}})
    owners = validate({"order": scope["order"]})
    anchor = _name(plan["anchor"])
    require(owners.get(anchor) in scope["primary"], "anchor must be a primary job")
    require(scope["order"][owners[anchor]][0] == anchor, "anchor must lead its side")
    cols, schedule = plan["columns"], plan["decisions"]
    require(type(cols) is list and 1 <= len(cols) <= 12, "expected 1 to 12 columns")
    names = set(map(_name, cols))
    require(
        len(names) == len(cols) and names <= set(scope["required"]),
        "columns must name distinct required factors",
    )
    require(
        type(schedule) is list and 1 <= len(schedule) <= MAX_DECISIONS,
        "expected 1 to 128 decisions",
    )
    require(len(owners) * len(schedule) <= MAX_WORK, "at most 1024 paired jobs in a plan")
    base, trial = tick(plan["base"]), tick(plan["trial"])
    require(base != trial, "actions must differ")
    last = -1
    seen = set()
    for row in schedule:
        _object(row)
        fields(row, "id", "at")
        key, at = _name(row["id"]), tick(row["at"])
        require(
            key not in seen and last < at,
            "unique decisions in strictly increasing order required",
        )
        require(at + max(base, trial) + 1 < END, "no clock space left to finish")
        seen.add(key)
        last = at
    return fingerprint([VERSION, plan])


def _bill(plan, at, item):
    ready = tick(item["ready"])
    require(at <= ready <= item["seen"], "invalid comparison clock")
    scope = {**plan["scope"], "conditions": item["conditions"]}
    paired = compare_scope(item["case"], scope, ready + 1)
    require(paired["state"] == "matched", "pair incomplete, unmatched or not ready")
    anchor = plan["anchor"]
    jobs = []
    for side, view in paired["view"]["sides"].items():
        stats = view["costs"]
        for row in view["rows"]:
            job = row["id"]
            if job == anchor:
                require(
                    row["at"] == [at, at] and row["wait"] == [plan["base"], plan["trial"]],
                    "wrong decision or actions in pair",
                )
            else:
                require(
                    row["at"][0] >= at and row["action"] is True,
                    "another chosen wait changed or a job preceded the decision",
                )
            jobs.append(
                {
                    "id": job,
                    "side": side,
                    "limit": scope["limits"][side],
                    "base": stats["left"]["jobs"][job][-1],
                    "trial": stats["right"]["jobs"][job][-1],
                }
            )
    summary = cost(jobs)
    require(summary["change"] == paired["summary"]["all"]["change"], "inconsistent accounting")
    end = [
        max(entry["costs"][a]["end"] for entry in paired["view"]["sides"].values())
        for a in ("left", "right")
    ]
    return {
        "ready": ready,
        "seen": item["seen"],
        "evidence": paired["evidence"],
        "jobs": jobs,
        "finish": end,
        **summary,
    }


class _Evidence:
    """Validate whole supplied batches, including suffixes outside the requested cut."""

    def __init__(self, plan):
        self.mark = plan_id(plan)
        self.plan = plan
        self.ids = {r["id"]: r["at"] for r in plan["decisions"]}
        self.pairs = {}
        self.acts = {}
        self.cells = {k: {} for k in self.ids}
        self.factors = {k: {} for k in self.ids}
        self.events = []
        self.last = -1

    def add(self, events, lower=0, upper=END):
        require(type(events) is list, "expected an array of receipts")
        for e in events:
            _object(e)
            kind = _name(e.get("kind"))
            k = _name(e.get("id"))
            require(k in self.ids, "undeclared decision")
            at = self.ids[k]
            stamp = tick(e.get("seen"))
            require(
                lower <= stamp < upper and stamp >= self.last,
                "receipt outside cut or out of order",
            )
            if kind == "cue":
                fields(e, "id", "kind", "column", "value", "known", "seen")
                name = _name(e["column"])
                require(
                    name in self.plan["columns"] and name not in self.cells[k],
                    "unknown or repeated column",
                )
                value, known = tick(e["value"]), tick(e["known"])
                require(known <= stamp, "local observation after receipt")
                self.cells[k][name] = [value, known, stamp]
                self._match(k, name)
            elif kind == "action":
                fields(e, "id", "kind", "value", "seen")
                value = tick(e["value"])
                require(stamp >= at and k not in self.acts, "early or duplicate action")
                require(value in (self.plan["base"], self.plan["trial"]), "undeclared action")
                self.acts[k] = [value, stamp]
            elif kind == "pair":
                fields(e, "id", "kind", "case", "conditions", "ready", "seen")
                require(k not in self.pairs, "duplicate pair")
                self.pairs[k] = _bill(self.plan, at, e)
                for name in self.plan["columns"]:
                    self.factors[k][name] = e["conditions"]["left"][name][self.plan["anchor"]][
                        0
                    ]
                    self._match(k, name)
            else:
                raise ValueError("unexpected receipt kind")
            self.last = stamp
            self.events.append(e)

    def _match(self, k, name):
        if name in self.cells[k] and name in self.factors[k]:
            require(
                self.cells[k][name][0] == self.factors[k][name],
                "local cue differs from paired condition",
            )

    def reading(self, key, before):
        cells = [self.cells[key].get(name) for name in self.plan["columns"]]
        return project(cells, self.ids[key], before)

    def receipt(self, key, before):
        item = self.pairs.get(key)
        return item if item and item["seen"] < before else None


def _divide(cols, target, examples, labels, explain):
    # Exact differences between opposing examples are the constraints.
    width = len(cols)
    pos = [r for r in examples if labels[r["id"]]]
    neg = [r for r in examples if not labels[r["id"]]]
    edges = []
    clash = None
    for p in pos:
        for row in compare(p["values"], neg):
            d = row["different"]
            edges.append(d)
            if not d and clash is None:
                clash = [p["id"], row["id"]]
    masks = minimal(width, edges)
    peers = [{**r, "gain": labels[r["id"]]} for r in compare(target["values"], examples)]
    # Empty explanations describe one-sided records, not evidence for transfer.
    exact_only = not edges
    applied = [list(range(width))] if exact_only or clash else masks
    results = [] if target["missing"] else votes(width, applied, peers)
    tally = Counter(r["state"] for r in results)
    if target["missing"]:
        state = "missing"
    elif clash:
        state = "conflict"
    elif set(tally) == {"gain"}:
        state = "consistent"
    elif set(tally) == {"other"}:
        state = "opposed"
    elif set(tally) == {"unseen"}:
        state = "unseen"
    else:
        state = "ambiguous"

    def matched(group):
        found = {x for v in results for x in v[group]}
        return [p["id"] for p in peers if p["id"] in found]

    out = {
        "state": state,
        "support": matched("gain"),
        "against": matched("other"),
        "clash": clash,
        "mode": "conflict" if clash else "exact" if exact_only else "minimal",
        "minimal_count": len(masks),
        "votes": dict(tally),
    }
    if explain:

        def names(m):
            return [cols[i] for i in m]

        out["minimal"] = [names(m) for m in masks]
        out["projections"] = [{**r, "mask": names(r["mask"])} for r in results]
        out["differences"] = (
            None
            if target["missing"]
            else [{**r, "different": names(r["different"])} for r in peers]
        )
    return out


def _prior(data, key, before, detail, local_scope=False):
    at = data.ids[key]
    target = data.reading(key, before)
    ids = []
    for name, t in data.ids.items():
        if t >= at:
            break
        item = data.receipt(name, before)
        ids.append(
            {
                "id": name,
                "at": t,
                "receipt": None if item is None else [item["ready"], item["seen"]],
            }
        )
    groups = pool(ids, at, before)
    absent = []
    examples = []
    labels = {}
    for k in groups["ready"]:
        cue = data.reading(k, before)
        if cue["missing"]:
            absent.append(k)
            continue
        examples.append({"id": k, "values": cue["values"]})
        labels[k] = data.pairs[k]["label"] == "gain"
    waiting = set(groups["pending"] + absent)
    result = _divide(data.plan["columns"], target, examples, labels, detail)
    if local_scope:
        from .localscope import _check

        result["local_scope"] = _check(data.plan["columns"], target, examples, labels)
    if detail:
        result["sources"] = [
            {
                **r,
                "cue": data.reading(r["id"], before),
                "label": data.pairs[r["id"]]["label"] if r["id"] in labels else None,
                "evidence": data.pairs[r["id"]]["evidence"] if r["id"] in labels else None,
            }
            for r in ids
        ]
        # Delete one whole eligible comparison, keeping all other records fixed.
        changes = []
        for i, source in enumerate(examples):
            alt = _divide(
                data.plan["columns"], target, examples[:i] + examples[i + 1 :], labels, False
            )
            changes.append(
                {
                    "without": source["id"],
                    "changed": alt["state"] != result["state"],
                    **{k: alt[k] for k in ("state", "mode", "support", "against", "clash")},
                }
            )
        result["leave_one_out"] = changes
    return {
        **result,
        "target": target,
        "usable": list(labels),
        "late": groups["late"],
        "pending": [k["id"] for k in ids if k["id"] in waiting],
        "no_pair": groups["pending"],
        "incomplete_cues": absent,
        "settled": not waiting and not target["missing"],
    }


def _actions(data, before):
    rows = []
    for k in data.ids:
        action = data.acts.get(k)
        actual = action[0] if action is not None and action[1] < before else None
        rows.append({"id": k, "base": data.plan["base"], "actual": actual})
    segments = spans(rows)
    single = {k: False for k in segments["normal"]}
    single.update({k: None for k in segments["unknown"]})
    for run in segments["runs"]:
        flag = run["single"]
        if len(run["ids"]) == 1 and not flag:
            flag = None
        single.update({k: flag for k in run["ids"]})
    return {r["id"]: r["actual"] for r in rows}, single, segments


def _report(data, before, focus, local_scope=False):
    require(
        type(local_scope) is bool and (not local_scope or focus is not None),
        "local scope requires a focused decision",
    )
    tick(before)
    if focus is not None:
        require(
            _name(focus) in data.ids and data.ids[focus] < before, "no such decision before cut"
        )
    actions, single, segments = _actions(data, before)
    rows = []
    score = Counter()
    for key, at in data.ids.items():
        if at >= before or (focus is not None and key != focus):
            continue
        past = _prior(data, key, before, focus is not None, local_scope)
        then = _prior(data, key, at + 1, False, local_scope)
        result = data.receipt(key, before)
        history = {k: past[k] for k in then}
        if result is not None:
            score["paired"] += 1
            if then["settled"] and then["state"] == "consistent":
                score["then_supported"] += 1
                score["then_" + result["label"]] += 1
            if past["settled"] and past["state"] == "consistent":
                score["supported"] += 1
                score[result["label"]] += 1
        rows.append(
            {
                "id": key,
                "at": at,
                "prior": past,
                "at_decision": then,
                "revised": then != history,
                "actual": actions[key],
                "single": single[key],
                "outcome": result,
            }
        )
    visible = [e for e in data.events if e["seen"] < before]
    return advice(
        schema=VERSION,
        plan=deepcopy(data.plan),
        plan_id=data.mark,
        evidence=fingerprint([VERSION, data.mark, before, visible]),
        before=before,
        received=len(visible),
        focus=focus,
        rows=rows,
        actions=segments,
        observed=dict(score),
    )


def review(case, before, *, focus=None, expect=None, local_scope=False):
    """Check one immutable input, exposing no receipts beyond the exclusive audit cut."""
    _object(case)
    fields(case, "plan", "events")
    data = _Evidence(case["plan"])
    if expect is not None:
        require(type(expect) is str and digest(expect) == data.mark, "wrong precedent plan")
    data.add(case["events"])
    return _report(data, before, focus, local_scope)


def explain(report):
    """Render the same bounded review. No policy or instruction is emitted."""
    states = {
        "consistent": "先例均获益",
        "opposed": "未见获益",
        "unseen": "没有先例",
        "conflict": "同条件有冲突",
        "missing": "条件缺证",
        "ambiguous": "意见不一或部分未见",
    }
    lines = [f"截止第 {report['before']} 拍前，按实收凭据复核。正数表示变慢。"]
    rows = report["rows"]
    brief = []
    for row in rows:
        p = row["prior"]
        brief.append(
            {
                "id": row["id"],
                "single": row["single"],
                **{k: p[k] for k in ("state", "support", "against", "pending")},
            }
        )
    lines.append(render(brief))
    cols = report["plan"]["columns"]

    def join(items):
        return "、".join(items) or "无"

    for r in rows:
        p, then = r["prior"], r["at_decision"]
        cells = p["target"]
        readings = []
        for i, col in enumerate(cols):
            v = (
                "缺证"
                if i in cells["missing"]
                else "当时不可见"
                if i in cells["late"]
                else str(cells["values"][i])
            )
            readings.append(f"{col}={v}")
        notes = "已收齐" if p["settled"] else "暂定，尚有缺证"
        actual = "缺证" if r["actual"] is None else str(r["actual"])
        lines.extend(
            [
                f"[{r['id']}] 第 {r['at']} 拍，实做等待 {actual}，{notes}。",
                "  " + "，".join(readings),
                f"  可比 {join(p['usable'])}。形成太晚 {join(p['late'])}。",
            ]
        )
        if r["revised"]:
            lines.append(
                f"  补件影响了复核。按当时实收凭据为{states[then['state']]}，当时待核 {join(then['pending'])}。"
            )
        if p["clash"]:
            lines.append("  相同条件得失相反，见 " + " 与 ".join(p["clash"]) + "。")
        if p["mode"] == "exact":
            lines.append("  未见正反两类，只查完整条件相同的先例。")
        for m in p.get("projections", []):
            lines.append(
                f"  看 {join(m['mask'])}，支持 {join(m['gain'])}，反面 {join(m['other'])}。"
            )
        for source in p.get("sources", []):
            receipt = source["receipt"]
            if receipt is not None:
                lines.append(
                    f"  {source['id']} 对照在第 {receipt[0]} 拍形成，第 {receipt[1]} 拍收到。"
                )
        for change in p.get("leave_one_out", []):
            if change["changed"]:
                lines.append(
                    f"  固定其余记录，去掉 {change['without']} 后为{states[change['state']]}。"
                )
        if "local_scope" in p:
            from .localscope import _describe

            lines.extend(_describe(p["local_scope"]))
            if p["local_scope"] != then["local_scope"]:
                lines.append("  原拍另查所得如下。")
                lines.extend(_describe(then["local_scope"]))
        outcome = r["outcome"]
        if outcome:
            lines.append(
                f"  另列事后对照，合计 {outcome['change']:+d}，慢件 {join(outcome['slower'])}，快件 {join(outcome['faster'])}。"
            )
            for name, s in outcome["sides"].items():
                lines.append(
                    f"  {name} 方合计 {s['change']:+d}，最慢变化 {s['worst']:+d}，超时件数变化 {s['late']:+d}。"
                )
        else:
            lines.append("  本件对照未收齐。")
    return "\n".join(lines)
