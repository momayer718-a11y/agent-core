"""Render a host's source assessment without changing evidence or permissions."""

from json import dumps
from re import fullmatch
from unicodedata import category

__all__ = ("render",)

_FIELDS = {"id", "state", "sources", "reason"}
_LABELS = {
    "unique": "给定条件下唯一",
    "multiple": "多个解释",
    "incomplete": "记录未齐",
    "conflict": "矛盾",
    "empty": "暂无取用",
}
_NO_NAMES = {
    "incomplete": "尚未列出，仍需补查",
    "conflict": "无相容解释，需复核记录和假设",
    "empty": "暂无取用记录",
}


def _valid_id(value: object) -> bool:
    return type(value) is str and fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None


def _line(value: object) -> bool:
    if type(value) is not str or not value.strip():
        return False
    return not any(category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)


def render(rows: list[dict]) -> str:
    """按原行序说明候选、限制和原因。无效投影抛 ValueError。"""
    if type(rows) is not list or not rows:
        raise ValueError("来源说明必须是非空列表")
    seen = set()
    lines = [
        f"取用来源 · 共 {len(rows)} 项",
        "需核实假设。候选无法证明因果，本清单不授权任何操作。",
    ]
    for i, row in enumerate(rows, 1):
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError(f"第 {i} 项字段不完整或多余")
        key, state = row["id"], row["state"]
        sources, reason = row["sources"], row["reason"]
        if not _valid_id(key) or key in seen:
            raise ValueError(f"第 {i} 项编号无效或重复")
        if type(state) is not str or state not in _LABELS:
            raise ValueError(f"第 {i} 项状态无效")
        if (type(sources) is not list or not all(map(_valid_id, sources))
                or len(set(sources)) != len(sources)):
            raise ValueError(f"第 {i} 项来源列表无效或重复")
        if ((state == "unique" and len(sources) != 1)
                or (state == "multiple" and len(sources) < 2)
                or (state in ("conflict", "empty") and sources)):
            raise ValueError(f"第 {i} 项候选数量与状态不符")
        if not _line(reason):
            raise ValueError(f"第 {i} 项原因须为安全的非空单行文字")
        seen.add(key)
        names = "、".join(f"[{s}]" for s in sorted(sources))
        if names and state == "incomplete":
            names += "（待补查）"
        lines.extend((
            "",
            f"[{key}] {_LABELS[state]}",
            "  候选来源  " + (names or _NO_NAMES[state]),
            "  原因  " + dumps(reason, ensure_ascii=False),
        ))
    return "\n".join(lines)
