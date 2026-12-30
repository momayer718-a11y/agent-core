"""Command-line entry points for pre-request checks. Independent of the work ledger."""

from tempfile import TemporaryDirectory

from .contract import require
from .files import load_json
from .guard import Guard, advice, horizon, profile
from .learner import fit
from .notices import render
from .returning import ReturnGuard
from .watchbook import inspect_book, open_book, record


def register(add):
    cmd = add("profile", "从常态记录中查看关联、范围、未归属通道")
    cmd.add_argument("reference")
    cmd.add_argument("--confirm-return", action="store_true", help="另列自动识别到的回归条件")
    cmd = add("watch", "在下一次请求出现前，检查各项经验的依据")
    cmd.add_argument("reference")
    cmd.add_argument("records")
    cmd.add_argument("--before", type=int, required=True, help="只使用在这拍之前到达的读数")
    cmd.add_argument("--json", action="store_true", help="附上取值、分组和异常详情")
    add("horizon", "已知状态表下，查找可能导致不同结果的最短后续请求").add_argument("case")
    add("warning-demo", "在临时目录演示先记录暂缓范围，再核对实际结果").add_argument(
        "--json", action="store_true"
    )

    cmd = add("open-book", "为一段连续运行固定经验表和常态样本，不接入工作账本")
    cmd.add_argument("book", help="一个独立的新目录")
    cmd.add_argument("table")
    cmd.add_argument("reference")
    cmd.add_argument(
        "--confirm-return",
        action="store_true",
        help="仅限自动归组。单值越界后等到正常反向落点再解除",
    )
    cmd.add_argument("--start", action="store_true", help="仅在确认第一项来自真实起点时指定")
    for name, title in [
        ("prepare", "先记录这一拍所有请求的暂缓范围，尚不指定请求"),
        ("advise", "使用刚登记的范围和固定表给出本机建议"),
        ("feedback", "追加可迟到的实际结果，停用有反例的建议"),
    ]:
        cmd = add(name, title)
        cmd.add_argument("book")
        cmd.add_argument("--at", required=True, help="上次写入回执中的完整 checkpoint")
        if name != "advise":
            cmd.add_argument("--tick", type=int, required=True, help="本次事件登记时点")
        if name == "prepare":
            cmd.add_argument("records", help="从上次准备到本次准备之前新到的读数")
        else:
            cmd.add_argument("id", help="本次请求的唯一编号")
            cmd.add_argument("query" if name == "advise" else "outcome")
    cmd = add("audit-book", "重新计算全部暂缓范围、原始建议和可能首次出错的位置")
    cmd.add_argument("book")
    cmd.add_argument("--text", action="store_true", help="中文概览和未完成的准备")
    cmd.add_argument("--check", help="验证这份外部保留的检查点仍在历史中")


def dispatch(a):
    require(a.since is None, "this tool does not read a workspace checkpoint")
    op = a.action
    if op == "profile":
        ref = load_json(a.reference)
        return ReturnGuard(ref).info if a.confirm_return else profile(ref)
    if op == "watch":
        frame = Guard(load_json(a.reference)).scan(load_json(a.records), a.before)
        return frame if a.json else render(frame["rows"])
    if op == "horizon":
        return horizon(load_json(a.case))
    if op == "warning-demo":
        return demo(a.json)
    if op == "open-book":
        return open_book(
            a.book,
            load_json(a.table),
            load_json(a.reference),
            start=a.start,
            confirm_return=a.confirm_return,
        )
    if op == "audit-book":
        report = inspect_book(a.book, check=a.check)
        return summary(report) if a.text else report
    if op == "prepare":
        cmd = {"op": op, "tick": a.tick, "records": load_json(a.records)}
    elif op == "advise":
        cmd = {"op": op, "id": a.id, "query": a.query}
    else:
        require(op == "feedback", "unknown advice command")
        cmd = {"op": op, "id": a.id, "tick": a.tick, "outcome": a.outcome}
    return record(a.book, a.at, cmd)


def example():
    table = fit([{"run": r, "steps": [["west", "ok"], ["east", "ok"]]} for r in ["one", "two"]])
    reference = {
        "samples": [
            {"tick": i, "query": q, "values": {"a": x, "b": x, "c": y}}
            for i, (q, x, y) in enumerate(
                [(None, 0, 0), ("west", 10, 0), ("east", 10, 8), ("west", 2, 8), ("east", 2, 1)]
            )
        ]
    }
    return table, reference


def demo(json_output=False):
    table, reference = example()
    with TemporaryDirectory() as folder:
        head = open_book(folder, table, reference)["checkpoint"]
        for i, q in enumerate(("west", "east"), 1):
            readings = [
                {"source": k, "tick": i - 1, "seen": i - 1, "value": v}
                for k, v in zip("abc", [7, 5, 6])
            ]
            receipt = record(folder, head, {"op": "prepare", "tick": i, "records": readings})
            decision = record(
                folder, receipt["checkpoint"], {"op": "advise", "id": q, "query": q}
            )
            head = decision["checkpoint"]
        for q, y in (("east", "ok"), ("west", "late")):
            head = record(folder, head, {"op": "feedback", "id": q, "outcome": y, "tick": 3})[
                "checkpoint"
            ]
        report = inspect_book(folder, check=head)
    frame = report["receipts"][1]["frame"]
    if json_output:
        return advice(frame=frame, decisions=report["decisions"], score=report["score"])
    return "\n".join(
        [
            "第 1 拍之前，尚未知道接下来会被问到什么。",
            "常态里 a 与 b 都在 0 到 10 之间，且总是相等。这次读到了 7 和 5。",
            render(frame["rows"]),
            "第 1 拍问 west，旧表会答 ok，已暂缓。第 2 拍问 east，仍答 ok。",
            "第 3 拍先收到 east 的 ok，再收到 west 的 late。",
            f"重放确认原表首错在第 {report['score']['first'][0]} 项，拦下 {report['score']['saved']} 个错答，误停 {report['score']['cost']} 个正确建议。",
        ]
    )


def summary(report):
    """Describe only what the committed book can establish."""
    result = report["first_error"]
    counts = report["score"]
    verdict = {
        "flagged": "请求出现前已经标出。",
        "unavailable": "当时依据不足而暂缓，不能算提前识别。",
        "missed": "当时没有预警。",
        "unresolved": "仍有反馈未到，首次出错位置未定。",
        "no_observed_error": "已核对的旧建议中尚未发现错答。",
    }[result["verdict"]]
    first = result["position"]
    label = f"原表首错在第 {first} 项 [{result['query']}]，" if first else ""
    lines = [
        f"建议记录 {report['seq']} · 仅供复核，不授予权限。",
        label + verdict,
        f"原表已知正确 {counts['correct']}，错误 {counts['wrong']}，待反馈 {counts['pending']}，原本未答 {counts['unanswered']}。",
        f"暂缓 {counts['withheld']}，其中已知拦下错答 {counts['saved']}，误停正确建议 {counts['cost']}。",
    ]
    missing = [d["id"] for d in report["decisions"] if d["observed"] is None]
    if missing:
        lines.append("未收反馈  " + "、".join(missing))
    if report["stopped"]:
        lines.append("已有相反反馈  " + "、".join(sorted(report["stopped"])))
    if report["pending"] is not None:
        lines.extend(
            [
                f"第 {report['pending']['before']} 拍已准备，尚待请求。",
                render(report["pending"]["rows"]),
            ]
        )
    lines.append("检查点  " + report["checkpoint"])
    return "\n".join(lines)
