"""Offline comparison of two declared job histories with separate audit clocks."""

from .contract import fields, fingerprint, identifier, require
from .earlygaps import gaps
from .firstfork import diff, locate
from .guard import advice
from .lagparts import parts
from .prefixcert import certify
from .sightline import frame
from .splitlog import asof
from .twoview import render
from .viewgroups import groups

VERSION = "contrast-1"
KINDS = ("arrive", "wait", "send", "done", "known")
ARMS = ("left", "right")
COLUMNS = ("age", "wait", "sent_after", "done_after", "known_after")
MAX_JOBS = 128
END = (1 << 63) - 1  # reserved for the exclusive final cut
_MISSING = (None, None)


def _id(x):
    require(type(x) is str, "expected a plain identifier")
    return identifier(x)


def validate(manifest):
    """Validate an order-only manifest and return job to side membership."""
    fields(manifest, "order")
    require(all(type(k) is str for k in manifest), "invalid manifest key")
    order = manifest["order"]
    require(type(order) is dict and 1 <= len(order) <= 8, "expected 1 to 8 sides")
    found = {}
    for side, ids in order.items():
        _id(side)
        require(type(ids) is list and ids, "expected a nonempty job list")
        require(len(found) + len(ids) <= MAX_JOBS, "at most 128 jobs in total")
        for name in ids:
            require(_id(name) not in found, "repeated job identifier")
            found[name] = side
    return found


def _chronology(all_fields, order, owner):
    """Check existence of a physical completion even for sparse or unselected receipts.

    Take the earliest feasible value for every hole. Later choices can only increase
    subsequent lower bounds. These witnesses are never used for the comparison.
    """
    for entries in all_fields.values():
        require(entries.keys() <= owner.keys(), "receipt for an undeclared job")
        for ids in order.values():
            prev = -1
            for name in ids:
                record = entries.get(name, {})
                arrive = record.get("arrive", (prev + 1,))[0]
                require(arrive > prev, "arrivals conflict with declared order")
                prev = arrive
                wait, stamp = record.get("wait", (0, arrive))
                require(stamp >= arrive, "wait reported before decision")
                send = record.get("send", (arrive + wait,))[0]
                done = record.get("done", (send + 1,))[0]
                known = record.get("known", (done,))[0]
                require(
                    arrive + wait <= send < done <= known < END, "impossible job chronology"
                )


def _latest(pair):
    return None if None in pair else max(pair)


def _arm(entries, ids):
    vals = []
    stamps = []
    for name in ids:
        data = entries.get(name, {})
        pairs = [data.get(k, _MISSING) for k in KINDS]
        vals.append([v for v, _ in pairs])
        stamps.append([t for _, t in pairs])
    cert = certify(stamps)
    # A missing arrival blocks the cadence estimate, even if some later ones are known.
    stop = next((i for i, r in enumerate(vals) if r[0] is None), len(vals))
    pace = gaps([v[0] for v in vals[:stop]], 5)
    pace.extend([None] * (len(ids) - stop))
    return vals, stamps, cert, pace


def _position(rows, key, stamp):
    """The proof time for a first difference includes all earlier equalities."""
    result = locate([r[key] for r in rows])
    first = result["first"]
    result["id"] = None if first is None else rows[first]["id"]
    result["blocked_by"] = None if result["gap"] is None else rows[result["gap"]]["id"]
    result["proved_at"] = None
    if result["state"] != "unknown":
        end = len(rows) if first is None else first + 1
        result["proved_at"] = max(r[stamp] for r in rows[:end])
    return result


def _relation(local, action):
    if "unknown" in (local["state"], action["state"]):
        return "unknown"
    if action["first"] is None:
        return "neither" if local["first"] is None else "local_only"
    if local["first"] is None:
        return "action_only"
    if local["first"] == action["first"]:
        return "together"
    return "local_first" if local["first"] < action["first"] else "action_first"


def _cells(ids, views):
    where = diff(*views)
    if where is None:
        return None
    i, j = where
    return {"from": ids[i], "field": COLUMNS[j], "values": [v[i][j] for v in views]}


def _overlap(views, names):
    stat = groups(views)
    if stat["first"] is not None:
        stat["first"] = [names[k] for k in stat["first"]]
    stat["decisions"] = len(views)
    return stat


def _costs(matched):
    left, right = map(parts, matched)
    more = []
    less = []
    for name, v in left["jobs"].items():
        t = right["jobs"][name][-1]
        if t > v[-1]:
            more.append(name)
        if t < v[-1]:
            less.append(name)
    return {
        "left": left,
        "right": right,
        "paired": len(matched[0]),
        "slower_right": more,
        "faster_right": less,
        "change": [b - a for a, b in zip(left["total"], right["total"], strict=True)],
    }


def _side(ids, data, focus):
    arms = [_arm(data[a], ids) for a in ARMS]
    matched = ({}, {})
    full, coarse, rows = [], [], []
    names = {}
    detail = None
    for i, name in enumerate(ids):
        views = []
        delays = []
        chosen = []
        sources = []
        for j, (vals, stamps, cert, pace) in enumerate(arms):
            at, w, *_ = vals[i]
            chosen.append(w)
            if None not in vals[i]:
                matched[j][name] = vals[i]
            view = lag = None
            if cert[i][0] is not None:
                view = frame(vals[:i], at)
                lag = [[None if v[3] is None else v[3] - v[2]] for v in view]
                if w is not None:
                    label = f"{j}.{i}"
                    names[label] = {"arm": ARMS[j], "id": name, "wait": w}
                    full.append({"id": label, "signal": view, "action": w})
                    coarse.append({"id": label, "signal": lag, "action": w})
            if focus == name:
                sources.append(
                    {
                        "arm": ARMS[j],
                        "at": at,
                        "frame": view,
                        "ready": cert[i],
                        "gap": pace[i],
                        "receipts": {k: data[ARMS[j]].get(k, {}) for k in ids[: i + 1]},
                    }
                )
            views.append(view)
            delays.append(lag)
        if name not in matched[0] or name not in matched[1]:
            for m in matched:
                m.pop(name, None)
        local_at = _latest([arm[2][i][0] for arm in arms])
        wait_at = _latest([arm[1][i][1] for arm in arms])
        joined = _latest([arm[2][i][1] for arm in arms])
        cell = None if local_at is None else _cells(ids, views)
        row = {
            "id": name,
            "local": None if local_at is None else cell is None,
            "returns": None if local_at is None else delays[0] == delays[1],
            "action": None if wait_at is None else chosen[0] == chosen[1],
            "wait": chosen,
            "at": [arm[0][i][0] for arm in arms],
            "gap": [arm[3][i] for arm in arms],
            "difference": cell,
            "local_at": local_at,
            "action_at": wait_at,
            "seen": joined,
        }
        if focus == name:
            detail = {"decision": row, "prior": ids[:i], "sources": sources}
        rows.append(row)
    local = _position(rows, "local", "local_at")
    action = _position(rows, "action", "action_at")
    return {
        "rows": rows,
        "local": local,
        "action": action,
        "returns": _position(rows, "returns", "local_at"),
        "relation": _relation(local, action),
        "fixed_rule": {"local": _overlap(full, names), "returns": _overlap(coarse, names)},
        "costs": _costs(matched),
    }, detail


def _outside(data, order):
    # First matched field by receipt clock, including all ties. This is not the
    # first physical change and need not be visible to the decision maker.
    first = {"value": None, "receipt": None}
    for side in sorted(order):
        for name in order[side]:
            a, b = (data[arm].get(name, {}) for arm in ARMS)
            for kind in KINDS:
                if kind not in a or kind not in b:
                    continue
                seen = max(a[kind][1], b[kind][1])
                for j, key in enumerate(first):
                    if a[kind][j] == b[kind][j]:
                        continue
                    if first[key] is None or seen < first[key]["at"]:
                        first[key] = {"at": seen, "fields": []}
                    if seen == first[key]["at"]:
                        first[key]["fields"].append(
                            {
                                "side": side,
                                "id": name,
                                "kind": kind,
                                "left": a[kind],
                                "right": b[kind],
                            }
                        )
    return first


def contrast(case, before, *, focus=None):
    """Distinguish observable history, submitted intent and external evidence.

    Assumes matched identities, comparable units and truthful timestamps. Hidden
    suffixes are validated but do not contribute to a valid prefix or its digest.
    """
    fields(case, "order", "events")
    require(all(type(k) is str for k in case), "invalid case key")
    order = case["order"]
    owner = validate({"order": order})
    if focus is not None:
        require(_id(focus) in owner, "unknown focus")
    events = case["events"]
    size = len(owner) * 10
    require(type(events) is list and len(events) <= size, "too many or invalid receipts")
    all_fields = asof(events, END)
    require(not events or events[-1]["seen"] < END, "last tick reserved for final cut")
    _chronology(all_fields, order, owner)
    data = asof(events, before)
    received = sum(len(v) for arm in data.values() for v in arm.values())
    sides = {}
    target = None
    for s in sorted(order):
        sides[s], detail = _side(order[s], data, focus)
        if detail is not None:
            target = {"side": s, **detail}
    missing = {
        a: {
            name: [k for k in KINDS if k not in data[a].get(name, {})]
            for name in owner
            if len(data[a].get(name, {})) < len(KINDS)
        }
        for a in ARMS
    }
    return advice(
        schema=VERSION,
        before=before,
        received=received,
        expected=size,
        complete=received == size,
        evidence=fingerprint([VERSION, order, before, data]),
        external=_outside(data, order),
        sides=sides,
        missing=missing,
        focus=target,
    )


_REL = {
    "unknown": "凭据不足，先后未定",
    "neither": "两项逐件相同",
    "local_only": "只有经历不同",
    "action_only": "只有行动不同",
    "together": "经历和行动在同一次决定首次不同",
    "local_first": "经历先出现差别",
    "action_first": "行动先出现差别",
}
_CN = {"arrive": "到达", "wait": "主动等待", "send": "递交", "done": "完成", "known": "获知"}
_CELL = dict(
    zip(COLUMNS, ("距到达", "主动等待", "递交用时", "完成用时", "获知用时"), strict=True)
)


def describe(view):
    """Compact Chinese handoff. Preserve missing evidence, clocks and asymmetric costs."""

    def val(x):
        return "未决" if x is None else str(x)

    text = [
        f"截止第 {view['before']} 拍前，已收到 {view['received']}/{view['expected']} 条凭据。",
        "分别比较同一方在两处的经历。左右顺序固定。收齐可晚于决定。",
    ]
    for key, label in (("value", "实物或意图"), ("receipt", "审计收件时间")):
        found = view["external"][key]
        if found:
            tags = "、".join(x["id"] + " " + _CN[x["kind"]] for x in found["fields"])
            text.append(f"审计方最先对出{label}差别在第 {found['at']} 拍，涉及 {tags}。")
        else:
            text.append(f"已配对的凭据里未见{label}差别。")
    for side, rep in view["sides"].items():
        text.append(f"\n{side}　{_REL[rep['relation']]}。")
        text.append(
            render([{k: r[k] for k in ("id", "local", "action", "seen")} for r in rep["rows"]])
        )
        text.append(
            f"依当前证据核定经历结论在第 {val(rep['local']['proved_at'])} 拍，行动结论在第 {val(rep['action']['proved_at'])} 拍。"
            if rep["relation"] != "unknown"
            else f"经历结论的核定拍为 {val(rep['local']['proved_at'])}，行动结论的核定拍为 {val(rep['action']['proved_at'])}。"
        )
        group = rep["fixed_rule"]["local"]
        text.append(
            f"已收齐的 {group['decisions']} 个决定中，仅凭本方经历的固定规则至少有 {group['minimum']} 个解释不了。"
        )
        c = rep["costs"]
        text.append(
            f"左右记录完整的 {c['paired']}/{len(rep['rows'])} 件，右边相对左边变慢 {len(c['slower_right'])} 件，变快 {len(c['faster_right'])} 件。"
        )
        if c["paired"]:
            text.append(
                f"这些工作从到达至完成共用 {c['left']['total'][-1]} 和 {c['right']['total'][-1]} 拍，最慢 {c['left']['worst']} 和 {c['right']['worst']} 拍。"
            )
            if c["slower_right"]:
                text.append("右边变慢的工作有 " + "、".join(c["slower_right"]) + "。")
            text.append(
                f"主动等待共计 {c['left']['total'][0]} 和 {c['right']['total'][0]} 拍，额外准备或排队共计 {c['left']['total'][1]} 和 {c['right']['total'][1]} 拍。"
            )
    if view["focus"]:
        f = view["focus"]["decision"]
        text.append(
            f"\n查看 {f['id']}，左右决定时刻 {val(f['at'][0])}、{val(f['at'][1])}，主动等待 {val(f['wait'][0])}、{val(f['wait'][1])} 拍。"
        )
        if f["difference"]:
            d = f["difference"]
            x, y = ("当时尚不可见" if v is None else str(v) for v in d["values"])
            text.append(
                f"按清单先对出的差别来自 {d['from']} 的{_CELL[d['field']]}，左 {x}，右 {y}。"
            )
        for source in view["focus"]["sources"]:
            arm = source["arm"]
            label = "左" if arm == "left" else "右"
            for prior in view["focus"]["prior"]:
                data = source["receipts"][prior]
                done = data.get("done", [None])[0]
                known, stamp = data.get("known", [None, None])
                if known is None or source["at"] is None:
                    state = "当时能否知道结果仍未决"
                elif known <= source["at"]:
                    state = "当时已知道结果"
                else:
                    state = "当时尚不知道结果"
                text.append(
                    f"{label}侧 {prior} 完成拍 {val(done)}，本方获知拍 {val(known)}，获知凭据收件拍 {val(stamp)}，{state}。"
                )
            missing = [
                k + " " + _CN[c]
                for k in view["focus"]["prior"]
                for c in KINDS
                if c not in source["receipts"][k]
            ]
            if source["at"] is None:
                missing.append(f["id"] + " 到达")
            if missing:
                text.append(
                    ("左" if arm == "left" else "右")
                    + "侧经历仍缺 "
                    + "、".join(missing)
                    + "。"
                )
    text.append("工作配对由输入声明。先后和时间差不能证明因果，不授权执行。")
    return "\n".join(text)
