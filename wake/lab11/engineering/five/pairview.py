"""A read-only Chinese summary of paired completion times supplied by the caller."""

from decimal import Decimal
from re import fullmatch

__all__ = ("render",)

_KEYS = {"side", "before", "after", "tail_delta", "late_delta", "slower"}


def _id(value):
    return type(value) is str and fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None


def _number(value, change=False):
    # Decimal converts an integer exactly, even beyond the optional digit
    # limit on str(int). Do not change any process-wide settings.
    return ("+" if change and value > 0 else "") + str(Decimal(value))


def render(rows: list[dict]) -> str:
    """按所属方和作业编号排序。只核对给定字段，不推断缺失记录或因果。"""
    if type(rows) is not list or not rows:
        raise ValueError("须提供非空的耗时清单")
    sides, jobs = set(), set()
    for row in rows:
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _KEYS):
            raise ValueError("耗时清单字段无效")
        side = row["side"]
        if not _id(side) or side in sides:
            raise ValueError("所属方编号无效或重复")
        sides.add(side)
        for key in ("before", "after", "tail_delta", "late_delta"):
            if type(row[key]) is not int:
                raise ValueError("耗时和件数须使用整数")
        if row["before"] < 0 or row["after"] < 0:
            raise ValueError("总耗时不能为负")
        if type(row["slower"]) is not list:
            raise ValueError("变慢作业须为列表")
        for job in row["slower"]:
            if not _id(job) or job in jobs:
                raise ValueError("变慢作业编号无效或重复")
            jobs.add(job)

    lines = [
        f"耗时核对 · 共 {len(rows)} 方",
        "从原始到达拍算到完成，含递交前等待。变化为后组减前组。",
        "仅核对所列数据，不授权任何操作，无法证明原因。",
    ]
    for row in sorted(rows, key=lambda r: r["side"]):
        a, b = row["before"], row["after"]
        slower = "、".join("[" + job + "]" for job in sorted(row["slower"]))
        lines.extend((
            "",
            f'[{row["side"]}] 总耗时  前组 {_number(a)} 拍 → 后组 {_number(b)} 拍'
            f'（变化 {_number(b-a, True)} 拍）',
            f'  最慢耗时变化  {_number(row["tail_delta"], True)} 拍'
            f'    超时件数变化  {_number(row["late_delta"], True)} 件',
            '  变慢作业  ' + (slower or "无"),
        ))
    return "\n".join(lines)
