"""把同一轮工作行和摘要渲染成中文纯文本。只给出接手提示，不执行操作。"""

from json import dumps
from re import fullmatch
from unicodedata import category

__all__ = ("render",)

_GROUPS = {"next": "可继续", "review": "待核验", "hold": "暂缓", "reusable": "可复用"}
_STATES = {
    "todo": ("未开始", "按计划开始。"),
    "stale": ("已失效", "重新检查失效项，不沿用旧结论。"),
    "submitted": ("已提交", "独立核验已有产物，不重复提交。"),
    "verified": ("已核验", "沿用已核验结果，不重复交付。"),
    "unknown": ("效果未知", "只读核对原操作结果，禁止重试。"),
    "blocked": ("受阻", "等待权限或材料齐备，再刷新清单。"),
    "conflict": ("冲突", "核对冲突记录，禁止覆盖或重交。"),
}
_WHEN_READY = {"todo": "next", "stale": "next", "submitted": "review", "verified": "reusable"}


def _valid_id(value: object) -> bool:
    return type(value) is str and fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None


def _line(value: object) -> bool:
    return type(value) is str and not any(
        category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value
    )


def _index(rows: list[dict]) -> dict[str, dict]:
    if type(rows) is not list or not rows:
        raise ValueError("计划必须是非空列表")
    items = {}
    for position, row in enumerate(rows, 1):
        if type(row) is not dict or row.keys() != {"id", "title", "state", "depends", "reason"}:
            raise ValueError(f"第 {position} 项的字段不完整或多余")
        key, state, parents = row["id"], row["state"], row["depends"]
        if not _valid_id(key) or key in items:
            raise ValueError(f"第 {position} 项的编号无效或重复")
        if type(state) is not str or state not in _STATES:
            raise ValueError(f"第 {position} 项的状态无效")
        if not _line(row["title"]) or not row["title"].strip() or not _line(row["reason"]):
            raise ValueError(f"第 {position} 项需要非空标题和安全的单行文本")
        if (type(parents) is not list or not all(map(_valid_id, parents))
                or len(set(parents)) != len(parents)):
            raise ValueError(f"第 {position} 项的依赖列表无效或重复")
        items[key] = row
    return items


def _partition(items: dict[str, dict]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    # Evaluate parents before children, then return to the host's original plan order.
    children = {key: [] for key in items}
    remaining = {}
    for key, row in items.items():
        remaining[key] = len(row["depends"])
        for parent in row["depends"]:
            if parent not in items:
                raise ValueError("计划中缺少被依赖的工作项")
            children[parent].append(key)
    ready = [key for key in items if not remaining[key]]
    waits = {}
    groups = {}
    while ready:
        key = ready.pop()
        row = items[key]
        waits[key] = [p for p in row["depends"] if groups[p] != "reusable"]
        groups[key] = "hold" if waits[key] else _WHEN_READY.get(row["state"], "hold")
        for child in children[key]:
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    if len(groups) != len(items):
        raise ValueError("计划中有循环依赖")
    result = {g: [] for g in _GROUPS}
    for key in items:
        result[groups[key]].append(key)
    return result, waits


def _check(summary: dict, parts: dict[str, list[str]], complete: bool) -> None:
    if type(summary) is not dict or summary.keys() != {"complete", *_GROUPS}:
        raise ValueError("摘要应只含完成标志和四个分组")
    if summary["complete"] is not complete:
        raise ValueError("完成标志必须是与工作状态一致的布尔值")
    for group, expected in parts.items():
        actual = summary[group]
        if type(actual) is not list or not all(map(_valid_id, actual)) or actual != expected:
            raise ValueError(f"{_GROUPS[group]}分组与计划顺序、状态或依赖不符")


def render(rows: list[dict], summary: dict) -> str:
    """校验并展示计划，组内保持输入顺序。无效或互相矛盾的快照抛 ValueError。

    仅核对所给快照。标题和原因按 JSON 字符串引用。返回值以换行分隔各行，
    末尾不加换行。不判断权限、时效或实际交付结果。
    """
    items = _index(rows)
    parts, waits = _partition(items)
    complete = len(parts["reusable"]) == len(items)
    _check(summary, parts, complete)
    lines = [
        f"工作交接 · 共 {len(items)} 项 · " + ("已全部核验" if complete else "尚未完成"),
        "  ".join(f"{label} {len(parts[g])} 项" for g, label in _GROUPS.items()),
    ]
    # Prefer checking an existing submission over initiating another task.
    candidates = parts["review"] or parts["next"]
    focus = candidates[0] if candidates else None
    for state in ("unknown", "conflict", "blocked"):
        affected = [k for k in parts["hold"] if items[k]["state"] == state]
        if focus is None:
            focus = next((k for k in affected if not waits[k]), None)
        if affected and focus not in affected and state != "blocked":
            name, action = _STATES[state]
            lines.append(f"注意  {len(affected)} 项{name}，{action}")
    if focus is None:
        lines.append("下一步  无待办，无需重复交付。")
    else:
        lines.append(f"下一步  [{focus}] {_STATES[items[focus]['state']][1]}")

    for group, label in _GROUPS.items():
        if not parts[group]:
            continue
        lines.extend(("", f"【{label}】"))
        for key in parts[group]:
            row = items[key]
            state = row["state"]
            name, action = _STATES[state]
            lines.append(f"  [{key}] {name}（{state}）  " + dumps(row["title"], ensure_ascii=False))
            if row["reason"]:
                lines.append("    原因  " + dumps(row["reason"], ensure_ascii=False))
            if waits[key]:
                lines.append("    等待依赖  " + "、".join(f"[{p}]" for p in waits[key]))
                if state == "verified":
                    action = "依赖未通过核验，暂不复用此结果。"
                elif state in _WHEN_READY:
                    action = "先等依赖核验通过，再刷新清单。"
            if key != focus and (group == "hold" or state == "stale"):
                lines.append("    处理  " + action)
    return "\n".join(lines)
