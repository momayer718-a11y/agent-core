"""Show two local comparisons in decision order, with a separate audit clock."""

from re import fullmatch

__all__ = ("render",)

_FIELDS = {"id", "local", "action", "seen"}
_STATE = {True: "相同", False: "不同", None: "未决"}


def _summary(rows, key):
    if not rows:
        return "暂无记录"
    gap = None
    for pos, row in enumerate(rows, 1):
        if row[key] is None and gap is None:
            gap = pos
        if row[key] is False:
            first = f"第一处已见不同在第 {pos} 件"
            if gap is not None:
                return first + f"，此前第 {gap} 件仍未决，最早位置未定"
            return first + "，最早位置已确定"
    if gap is not None:
        return f"尚未见不同，第 {gap} 件起有未决记录"
    return "逐件相同"


def render(rows: list[dict]) -> str:
    """依清单次序列出经历、主动等待及外部收齐拍。输入无效抛 ValueError。"""
    if type(rows) is not list:
        raise ValueError("复核清单须为列表")
    ids = set()
    body = []
    for pos, row in enumerate(rows, 1):
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _FIELDS):
            raise ValueError("复核条目字段不符")
        name = row["id"]
        if (type(name) is not str or fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name) is None
                or name in ids):
            raise ValueError("作业编号无效或重复")
        ids.add(name)
        local, action, seen = row["local"], row["action"], row["seen"]
        if any(v is not None and type(v) is not bool for v in (local, action)):
            raise ValueError("经历和行动须分别给出布尔值或空值")
        if seen is not None and (type(seen) is not int or not 0 <= seen < 2**63):
            raise ValueError("外部收齐拍无效")
        when = "未决" if seen is None else f"第 {seen} 拍"
        body.append(f"第 {pos} 件 [{name}]  本方经历 {_STATE[local]}  "
                    f"行动（主动等待） {_STATE[action]}  外部收齐 {when}")

    return "\n".join([
        f"两处决定对照 · 共 {len(rows)} 件",
        "仅复核当时的经历和行动，不能证明原因，不授权任何操作。",
        "本方经历  " + _summary(rows, "local"),
        "主动等待  " + _summary(rows, "action"),
        *body,
    ])
