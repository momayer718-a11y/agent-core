"""Read-only Chinese notices for a host-supplied assessment of an old table."""

from json import dumps
from re import fullmatch
from unicodedata import category

__all__ = ("render",)

_FIELDS = {"query", "state", "signals", "reason"}
_LABELS = {"hold": "暂缓", "unknown": "依据不足", "pass": "仍可参考"}


def _identifier(value: object) -> bool:
    return type(value) is str and fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None


def _reason(value: object) -> bool:
    if type(value) is not str or not value.strip():
        return False
    return not any(category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)


def render(rows: list[dict]) -> str:
    """按输入顺序列出各查询的建议、信号和原因。无效输入抛 ValueError。"""
    if type(rows) is not list or not rows:
        raise ValueError("建议清单必须是非空列表")
    seen = set()
    counts = dict.fromkeys(_LABELS, 0)
    lines = []
    for index, row in enumerate(rows, 1):
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError(f"第 {index} 项字段不完整或多余")
        key, state = row["query"], row["state"]
        signals, reason = row["signals"], row["reason"]
        if not _identifier(key) or key in seen:
            raise ValueError(f"第 {index} 项查询编号无效或重复")
        if type(state) is not str or state not in _LABELS:
            raise ValueError(f"第 {index} 项状态无效")
        if (type(signals) is not list or not all(map(_identifier, signals))
                or len(signals) != len(set(signals))):
            raise ValueError(f"第 {index} 项信号列表无效或重复")
        if state == "pass" and signals:
            raise ValueError(f"第 {index} 项仍可参考时信号列表须为空")
        if not _reason(reason):
            raise ValueError(f"第 {index} 项原因必须是非空、安全的单行文本")

        seen.add(key)
        counts[state] += 1
        refs = "、".join(f"[{name}]" for name in sorted(signals))
        lines.extend((
            "",
            f"[{key}] {_LABELS[state]}",
            "  信号  " + (refs or "未列出"),
            "  原因  " + dumps(reason, ensure_ascii=False),
        ))

    summary = " · ".join(f"{label} {counts[state]} 项" for state, label in _LABELS.items())
    return "\n".join([
        f"旧判断建议 · 共 {len(rows)} 项 · {summary}",
        "仅为建议，不授予权限，不改变已有的收件或复用结论。",
        *lines,
    ])
