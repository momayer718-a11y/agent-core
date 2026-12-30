"""Render a current recovery projection as Chinese plain text. No actions or I/O."""

from decimal import Decimal
from json import dumps
from re import fullmatch
from unicodedata import category

__all__ = ("render_recovery",)

_LABELS = {
    "todo": "未开始", "submitted": "已提交", "verified": "已核验",
    "unknown": "效果未知", "conflict": "冲突", "stale": "已失效", "blocked": "受阻",
}
_FIELDS = {"id", "title", "state", "roots", "missing", "reason"}


def _valid_id(value: object) -> bool:
    return type(value) is str and fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None


def _line(value: object) -> bool:
    return type(value) is str and not any(
        category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value
    )


def _check_gaps(missing: dict) -> None:
    if type(missing) is not dict:
        raise ValueError("缺页必须按来源列出")
    for source, ranges in missing.items():
        if not _valid_id(source) or type(ranges) is not list or not ranges:
            raise ValueError("来源编号无效或该来源没有缺页区间")
        end = -1
        for span in ranges:
            if type(span) is not list or len(span) != 2:
                raise ValueError("每个闭区间需要两个端点")
            low, high = span
            if type(low) is not int or type(high) is not int or low < 1 or high < low:
                raise ValueError("缺页端点必须是按顺序排列的正整数")
            if low <= end + 1:
                raise ValueError("缺页区间不得乱序、重叠或相邻")
            end = high


def _check(rows: list[dict]) -> None:
    if type(rows) is not list or not rows:
        raise ValueError("恢复清单必须是非空列表")
    ids = set()
    for pos, row in enumerate(rows, 1):
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError(f"第 {pos} 项的字段不完整或多余")
        key, state, roots = row["id"], row["state"], row["roots"]
        if not _valid_id(key) or key in ids:
            raise ValueError(f"第 {pos} 项的编号无效或重复")
        ids.add(key)
        if type(state) is not str or state not in _LABELS:
            raise ValueError(f"第 {pos} 项的状态无效")
        if not _line(row["title"]) or not row["title"].strip() or not _line(row["reason"]):
            raise ValueError(f"第 {pos} 项需要非空标题及安全的单行文本")
        if (type(roots) is not list or not all(map(_valid_id, roots))
                or len(set(roots)) != len(roots) or bool(roots) == (state == "verified")):
            raise ValueError(f"第 {pos} 项的根阻塞无效、重复或与状态不符")
        _check_gaps(row["missing"])
    if any(root not in ids for row in rows for root in row["roots"]):
        raise ValueError("根阻塞必须引用清单内的编号")


def _ids(keys: list[str]) -> str:
    return "、".join(f"[{key}]" for key in sorted(keys))


def _span(pair: list[int]) -> str:
    # Format only the endpoints, even for ranges larger than native machine words.
    left, right = pair
    start = format(Decimal(left), "f")
    label = start if left == right else start + "-" + format(Decimal(right), "f")
    return f"第 {label} 条"


def _advice(row: dict, waiting: bool) -> tuple[int, str]:
    """Lower priorities come first. A dependent item never starts a new action."""
    state, missing = row["state"], row["missing"]
    if waiting:
        if state in ("unknown", "conflict"):
            return 7, "先等上游核验，保留原记录，禁止重发。"
        return 7, "等上游核验通过，再刷新本项。"
    if state == "blocked":
        return 6, "等待权限或材料齐备，再刷新清单。"
    if state == "conflict":
        return 0, "保留原记录，只读核对冲突，禁止覆盖或重发。"
    if missing:
        source = min(missing)
        where = _span(missing[source][0])
        prefix = "暂不复用，" if state == "verified" else ""
        return 1, f"{prefix}先只读查找来源 [{source}] {where}，禁止重发原操作。"
    if state == "unknown":
        return 2, "只读核对原操作结果，禁止重发。"
    if state == "submitted":
        return 3, "独立核验已有产物，勿重复提交。"
    if state == "stale":
        return 4, "重查失效项，不沿用旧结论。"
    if state == "todo":
        return 5, "按计划开始本项。"
    return 8, "可复用已有结果。"


def render_recovery(rows: list[dict]) -> str:
    """校验单轮快照并给出恢复顺序、等待关系、逐来源缺页和独立可继续项。

    分组编号和来源按字典序，工作正文按计划顺序。无效结构抛 ValueError。
    不能据此确认版本、授权、整体完整性或实际交付结果。
    """
    _check(rows)
    details, available = [], []
    first = "全部已核验，无需重复交付。"
    priority = 8
    gaps = waiting = 0
    for row in rows:
        key, state, missing = row["id"], row["state"], row["missing"]
        parents = [k for k in row["roots"] if k != key]
        gaps += bool(missing)
        waiting += bool(parents)
        rank, action = _advice(row, bool(parents))
        if not parents and not missing and state in ("todo", "stale"):
            available.append(key)
        if rank < priority:
            priority = rank
            first = f"[{key}] {action}" if rank < 7 else "先核对根阻塞清单，暂缓相关工作。"
        title = dumps(row["title"], ensure_ascii=False)
        details.extend(("", f"[{key}] {_LABELS[state]}（{state}）  {title}"))
        if row["reason"]:
            details.append("  原因  " + dumps(row["reason"], ensure_ascii=False))
        if parents:
            details.append("  等待上游  " + _ids(parents))
            if key in row["roots"]:
                details.append("  本项也有未解除的阻塞。")
        for source in sorted(missing):
            spans = "、".join(map(_span, missing[source]))
            details.append(f"  缺页  来源 [{source}] {spans}")
        if state != "verified" or missing:
            details.append("  处理  " + action)
    lines = [
        f"恢复交接 · 共 {len(rows)} 项 · {gaps} 项缺页 · {waiting} 项等待上游",
        "下一步  " + first,
        "可继续  " + (_ids(available) if available else "无"),
    ]
    if priority < 8:
        lines.append("确认各来源记录完整后，按同一交付、同一版本核对。效果未知或冲突时禁止重发。")
    return "\n".join(lines + details)
