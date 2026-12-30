"""Render supplied case evidence in its original order, without interpreting it."""

from re import fullmatch

__all__ = ("render",)

_FIELDS = frozenset(("id", "state", "support", "against", "pending", "single"))
_STATES = {
    "missing": "条件缺证",
    "unseen": "没有先例",
    "consistent": "各组合都只见获益",
    "opposed": "各组合都仅见无益或受损",
    "ambiguous": "说法间分歧或未覆盖",
    "conflict": "同条件结论冲突",
}
_SINGLE = {
    True: "前后均照旧且仅此件偏离",
    False: "已证实不属于单件偏离",
    None: "未定",
}


def _identifier(value, used):
    if (type(value) is not str or fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is None
            or value in used):
        raise ValueError("编号无效或重复")
    used.add(value)


def _references(values):
    if type(values) is not list:
        raise ValueError("证据编号须为列表")
    used = set()
    for value in values:
        _identifier(value, used)
    return "、".join(values) if values else "无"


def render(rows: list[dict]) -> str:
    """原序列出每件工作的判断、证据与单件偏离情况。只核对输入形状。"""
    if type(rows) is not list:
        raise ValueError("工作清单须为列表")
    lines = [f"交接复核 · 共 {len(rows)} 件", "仅展示所给记录，不证明原因，不授权操作。"]
    if not rows:
        lines.append("暂无工作记录")
    seen = set()
    for pos, row in enumerate(rows, 1):
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _FIELDS):
            raise ValueError("工作记录字段不符")
        name = row["id"]
        _identifier(name, seen)
        state = row["state"]
        single = row["single"]
        if type(state) is not str or state not in _STATES:
            raise ValueError("未知复核状态")
        if single is not None and type(single) is not bool:
            raise ValueError("单件偏离须为布尔值或空值")
        support = _references(row["support"])
        against = _references(row["against"])
        pending = _references(row["pending"])
        lines.append(f"第 {pos} 件 [{name}]  状态 {_STATES[state]}  支持 {support}  "
                     f"反面 {against}  待核 {pending}  单件偏离 {_SINGLE[single]}")
    return "\n".join(lines)
