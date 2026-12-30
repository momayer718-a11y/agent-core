"""Paired offline cost accounting from the original arrivals, including unsubmitted time."""

from collections import Counter, defaultdict
from copy import deepcopy

from .bothgain import judge
from .contract import fields, fingerprint, identifier, require
from .guard import advice, tick
from .itemdiff import changes
from .jobtime import measure
from .localpast import prefixes
from .pairview import render
from .slots import occupancy
from .twostream import as_seen
from .unfinished import bounds

VERSION = "core.paired-work.1"
MAX_JOBS = 256
MAX_PAST = 16
LAST = 2**63 - 1
ARMS = ("base", "trial")


def _shape(data, *keys):
    fields(data, *keys)
    require(all(type(k) is str for k in data), "plain field names required")


def validate(manifest):
    """Bind the original arrivals, work, parties, capacity and optional preparation."""
    require(type(manifest) is dict, "expected a paired manifest")
    extra = ("ready",) if "ready" in manifest else ()
    _shape(manifest, "jobs", "capacity", *extra)
    jobs = manifest["jobs"]
    require(type(jobs) is dict and 2 <= len(jobs) <= MAX_JOBS, "need 2..256 jobs")
    occupancy({}, manifest["capacity"])
    empty = bounds(jobs, {}, 0)
    require(len(empty["floor"]) == 2, "expected exactly two parties")
    ready = manifest.get("ready", {k: v[1] for k, v in jobs.items()})
    require(
        type(ready) is dict
        and all(type(k) is str for k in ready)
        and ready.keys() == jobs.keys(),
        "readiness must cover the original jobs",
    )
    for k, (_, arrival, demand, _) in jobs.items():
        require(
            arrival <= tick(ready[k]) and ready[k] + demand < LAST,
            "impossible preparation or finish",
        )
    return fingerprint([VERSION, manifest])


def _check(case, before, focus):
    require(type(case) is dict and "events" in case, "expected a paired case with events")
    require(all(type(k) is str for k in case), "plain field names required")
    raw = {k: v for k, v in case.items() if k != "events"}
    version = validate(raw)
    jobs = raw["jobs"]
    if focus is not None:
        require(type(focus) is str and identifier(focus) in jobs, "unknown focus")
    rows = case["events"]
    require(
        type(rows) is list and len(rows) <= len(jobs) * 2,
        "expected at most two receipts per job",
    )
    visible = as_seen(rows, before)
    # Whole-input validity is checked even when the requested cut is early.
    for row in rows:
        k = row["id"]
        require(k in jobs and row["seen"] < LAST, "unknown job or unreachable receipt")
        _, arrival, demand, _ = jobs[k]
        sent, started, done = row["times"]
        require(
            sent >= raw.get("ready", {}).get(k, arrival) and done - started == demand,
            "preparation or service differs from the manifest",
        )
    seen = [r for r in rows if r["seen"] < before]
    return visible, version, fingerprint([version, before, seen])


def _past(jobs, times, ready, focus):
    """Test a restricted hypothesis: one deterministic binary answer for each suffix.

    No side name, clock, request name, future receipts, cost or identity of a
    return is an input to that hypothesis. Break simultaneous returns by values.
    """
    available = prefixes(jobs, times)
    names = sorted(jobs, key=lambda k: (jobs[k][1], k))
    trials = []
    detail = None
    for k in names:
        arrival = jobs[k][1]
        observed = available[k]
        known = sorted(
            (times[r][2], times[r][0] - jobs[r][1], times[r][2] - jobs[r][1])
            for r in observed["returned"]
        )
        signal = tuple((w, t) for _, w, t in known[-MAX_PAST:])
        eligible = ready.get(k, arrival) == arrival
        delayed = times[k][0] > arrival
        if eligible:
            trials.append((k, signal, delayed))
        if k == focus:
            detail = {
                "id": k,
                **observed,
                "recent": [list(p) for p in signal],
                "eligible": eligible,
                "delayed": delayed,
                "at": arrival,
            }
    curve = []
    for depth in range(MAX_PAST + 1):
        groups = defaultdict(Counter)
        first = {}
        conflict = None
        for job, seq, act in trials:
            key = seq[-depth:] if depth else ()
            groups[key][act] += 1
            if key not in first:
                first[key] = (job, act)
            elif conflict is None and first[key][1] != act:
                conflict = {"jobs": [first[key][0], job], "recent": [list(p) for p in key]}
        mistakes = sum(min(c[True], c[False]) for c in groups.values())
        curve.append(
            {
                "depth": depth,
                "groups": len(groups),
                "min_disagreements": mistakes,
                "repeated": sum(sum(c.values()) > 1 for c in groups.values()),
                "first": conflict,
            }
        )
    return {
        "choices": len(trials),
        "earliest_fit": next((r["depth"] for r in curve if not r["min_disagreements"]), None)
        if trials
        else None,
        "curve": curve,
        "focus": detail,
    }


def _account(jobs, times, ready, focus):
    score = measure(jobs, times)
    phases = {side: {"outside": 0, "queue": 0, "service": 0} for side in score["by_side"]}
    for k, v in score["by_job"].items():
        side = jobs[k][0]
        for part in phases[side]:
            phases[side][part] += v[part]
    histories = _past(jobs, times, ready, focus)
    return {**score, "segments": phases, "history": histories, "times": deepcopy(times)}


def balance(case, before, *, focus=None):
    """Only a complete, capacity-compatible pair gets a joint verdict."""
    views, version, evidence = _check(case, before, focus)
    jobs, capacity = case["jobs"], case["capacity"]
    partial = {arm: bounds(jobs, views[arm], before) for arm in ARMS}
    occupied = {arm: occupancy(views[arm], capacity) for arm in ARMS}
    complete = all(not x["missing"] for x in partial.values())
    overloaded = any(x["over"] for x in occupied.values())
    state = "over_capacity" if overloaded else "complete" if complete else "incomplete"
    result = advice(
        state=state,
        complete=complete,
        before=before,
        version=version,
        evidence=evidence,
        capacity=capacity,
        declared_ready="ready" in case,
        received=sum(map(len, views.values())),
        bounds=partial,
        occupancy=occupied,
        arms=None,
        delta=None,
        verdict=None,
    )
    if state != "complete":
        return result
    runs = {arm: _account(jobs, views[arm], case.get("ready", {}), focus) for arm in ARMS}
    base, trial = (runs[k] for k in ARMS)
    delta = changes(
        jobs, *({k: r["total"] for k, r in a["by_job"].items()} for a in (base, trial))
    )
    verdict = judge(base["by_side"], trial["by_side"])
    safe = not any(d > 0 for d in delta["delta"].values())
    tail = trial["end"] - base["end"]
    verdict.update(
        no_slower=safe,
        clean_joint=verdict["joint"] and safe,
        end_delta=tail,
        cleared_no_later=tail <= 0,
    )
    result.update(arms=runs, delta=delta, verdict=verdict)
    return result


def describe(data):
    text = [f"截止第 {data['before']} 拍之前　收到 {data['received']} 份完成凭据。"]
    if data["verdict"] is None:
        text.append(
            "服务占用超过容量，不能比较。"
            if data["state"] == "over_capacity"
            else "记录未齐，不能判断双方是否获益。"
        )
        for arm, label in zip(ARMS, ("原组", "试行"), strict=True):
            row = data["bounds"][arm]
            use = data["occupancy"][arm]
            text.append(f"{label}　缺件 {', '.join(row['missing']) or '无'}")
            text.append(
                "  总耗时下界　" + "、".join(f"{k} {v} 拍" for k, v in row["floor"].items())
            )
            if use["over"]:
                text.append(f"  第 {use['first']} 拍超容　" + ", ".join(use["witness"]))
        text.append("缺凭据的工作可能已经做完。仅供核对，不授权执行。")
        return "\n".join(text)
    base, trial = (data["arms"][k] for k in ARMS)
    v = data["verdict"]

    def yes(b):
        return "是" if b else "否"

    text.append(
        f"双方改善　{yes(v['joint'])}　逐件无损　{yes(v['no_slower'])}　合计节省 {v['net']} 拍"
    )
    text.append(f"清空时刻　{base['end']} → {trial['end']} 拍")
    rows = []
    for side, a in base["by_side"].items():
        b = trial["by_side"][side]
        rows.append(
            {
                "side": side,
                "before": a["total"],
                "after": b["total"],
                "tail_delta": b["worst"] - a["worst"],
                "late_delta": b["late"] - a["late"],
                "slower": data["delta"]["sides"][side]["slower"],
            }
        )
    text.append(render(rows))
    for label, arm in (("原组", base), ("试行", trial)):
        text.append(f"{label}　递交前 / 排队 / 服务")
        for k, c in arm["segments"].items():
            text.append(f"  [{k}] {c['outside']} / {c['queue']} / {c['service']} 拍")
        hist = arm["history"]
        f = hist["focus"]
        if f:
            text.append(f"  [{f['id']}] 到达时已返还　" + (", ".join(f["returned"]) or "无"))
            text.append(
                f"  参与等走比较　{yes(f['eligible'])}　晚于到达递交　{yes(f['delayed'])}"
            )
        n = hist["curve"][-1]
        text.append(f"  最近至多 {MAX_PAST} 次返还，同史异选至少 {n['min_disagreements']} 件。")
        if n["first"]:
            text.append("  首对反例　" + "、".join(n["first"]["jobs"]))
    text.append("同史仅比较本方已返还的两段耗时。相合不能证明采用了这种规则。")
    if not data["declared_ready"]:
        text.append("未声明准备时刻，按到达即可递交核对。等待可能另有原因。")
    return "\n".join(text)
