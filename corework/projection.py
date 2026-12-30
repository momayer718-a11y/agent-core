"""Combine prior local events with live evidence. Every read is advisory."""

from .continuity import handoff
from .contract import fields, fingerprint, require
from .evidence import snapshot
from .files import AbsentFile, hash_file, read_receipt
from .reconcile import reconcile


def observe(root, history, item):
    """Read a single receiver-owned snapshot. Never execute or deliver."""
    require(item.submission is not None, "nothing has been submitted")
    require(item.allows("review"), "receiver access revoked")
    if history.plan["version"] == 2:
        return snapshot(root, history.plan, item)[0]
    name = item.spec["id"]
    expected = {
        "id": name,
        "target": item.spec["target"],
        "revision": item.revision,
        "digest": item.submission["digest"],
    }
    result = {"revision": item.revision, "state": "unknown", "evidence": None}
    try:
        evidence = read_receipt(root, name, item.revision)
        fields(evidence, "workspace", "ticket", "records")
        require(evidence["ticket"] == fingerprint(item.submission["scope"]), "wrong ticket")
        require(evidence["workspace"] == history.plan["id"], "foreign workspace")
        records = evidence["records"]
        state = reconcile([expected], records)[name]
        if any(row["origin"] != history.plan["receiver"] for row in records):
            state = "conflict"
        result.update(state=state, evidence=fingerprint(evidence))
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        # A corrupt, wrong-scope or unreadable observation must not become a retry.
        result["state"] = "conflict"
    return result


def _effect(root, history, item, observations):
    """Hold unresolved effects even when a source or access generation changed."""
    if not item.submission:
        return None
    if not item.allows("review"):
        return "blocked", "接收方核验权限已撤销"
    review = item.review
    if history.plan["version"] == 2:
        live, info = snapshot(root, history.plan, item)
        observations[item.spec["id"]] = info
        if live["state"] == "conflict":
            return "conflict", info["reason"]
        if live["state"] == "unknown":
            if review and review["state"] == "conflict":
                return "conflict", "上次核验有冲突，" + info["reason"]
            return "unknown", info["reason"]
        if (
            not review
            or review["epoch"] != item.grants["review"]["epoch"]
            or review["state"] != "verified"
        ):
            return "submitted", "记录已到齐，等待接收方按当前授权复核原交付，禁止重发"
        if live["evidence"] != review["evidence"]:
            return "conflict", "接收记录与已核验的版本不一致，禁止重发"
        return None
    if review and review["state"] != "verified":
        if review["state"] == "conflict":
            return "conflict", "上次核验有冲突，接收方需重新核对原交付"
        return "unknown", "上次未见收件证据，先查原交付，禁止重发"
    if not review or review["epoch"] != item.grants["review"]["epoch"]:
        return "submitted", "等待接收方按当前授权核验原交付"
    live = observe(root, history, item)
    if live["state"] == "unknown":
        return "unknown", "收件凭据缺失，禁止重发"
    if live["state"] != "verified" or live["evidence"] != review["evidence"]:
        return "conflict", "收件凭据有冲突、不可读或范围不符"
    return None


def _classify(root, history, item, prior, input_hashes, observations):
    held = _effect(root, history, item, observations)
    if held:
        return held
    if not item.allows("submit") or not item.allows("review"):
        return "blocked", "本项提交或核验权限已撤销"
    pending = next((p for p in item.spec["depends"] if prior[p]["state"] != "verified"), None)
    if pending is not None:
        return ("stale" if item.submission else "blocked"), f"依赖项 {pending} 尚不可用"
    try:
        for filename in item.spec["inputs"]:
            input_hashes.append(hash_file(root, filename))
        for filename in item.spec.get("watch", []):
            try:
                input_hashes.append(hash_file(root, filename))
            except AbsentFile:
                input_hashes.append("absent")
    except (OSError, ValueError):
        return "blocked", "声明的输入缺失或无法安全读取"
    if not item.submission:
        return "todo", "计划内尚未提交"
    saved = item.submission["scope"]
    if item.invalidated != saved["invalidation"]:
        return "stale", "已有明确的失效记录"
    if item.grants["submit"]["epoch"] != saved["worker_epoch"]:
        return "stale", "提交方授权代次已变化"
    if saved["inputs"] != input_hashes:
        return "stale", "输入内容已变化"
    if any(history.items[p].approval != stamp for p, stamp in saved["parents"].items()):
        return "stale", "上游结果已换版或重新核验"
    try:
        actual = hash_file(root, item.spec["artifact"])
    except (OSError, ValueError):
        return "stale", "本地产物缺失或无法安全读取"
    if actual != item.submission["digest"]:
        return "stale", "本地产物与原交付不同"
    return "verified", "产物、依赖、授权和接收凭据均吻合"


def project(root, history):
    """Sample the workspace once in dependency order, display in plan order."""
    indexed, inputs, revisions, observations = {}, {}, {}, {}
    for name in history.order:
        item = history.items[name]
        inputs[name] = []
        state, reason = _classify(root, history, item, indexed, inputs[name], observations)
        indexed[name] = {
            "id": name,
            "title": item.spec["title"],
            "depends": item.spec["depends"],
            "state": state,
            "reason": reason,
        }
        revisions[name] = item.revision
    rows = [indexed[name] for name in history.items]
    summary = handoff(rows)
    tickets = {
        n: fingerprint(history.scope(history.items[n], inputs[n])) for n in summary["next"]
    }
    view = {
        "workspace": history.plan["id"],
        "seq": history.seq,
        "plan_digest": history.plan_hash,
        "total": len(rows),
        "rows": rows,
        "summary": summary,
        "revisions": revisions,
        "submitted_tickets": {
            n: fingerprint(it.submission["scope"])
            for n, it in history.items.items()
            if it.submission
        },
        "tickets": tickets,
    }
    if history.plan["version"] == 2:
        view["observations"] = observations
    return view, inputs
