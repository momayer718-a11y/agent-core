"""Offline attribution commands, with no dependency on a workspace authorization."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .contract import fields, require
from .files import load_json
from .guard import advice
from .trace import describe, trace
from .tracebook import extend_trace, inspect_trace, open_trace

COMMANDS = ("trace", "trace-demo", "open-trace", "extend-trace", "audit-trace")


def register(add):
    check = add("trace", "从取用、返还与接收范围核对可能来源")
    check.add_argument("case")
    check.add_argument("--before", type=int, required=True, help="仅用在这拍之前收到的记录")
    check.add_argument("--focus", help="为指定取用逐来源给出完整解释")
    check.add_argument("--text", action="store_true", help="显示中文摘要，省略分配细节")
    check.add_argument("--exit-lag", type=int, help="允许从内部交货到外部取用最多等待几拍")
    check.add_argument("--max-lag", type=int, help="允许每份返还读数最多报晚几拍，另查整批归属")
    demo = add("trace-demo", "在临时目录演示一次等待、补证与推翻")
    demo.add_argument("--json", action="store_true")
    start = add("open-trace", "在独立目录固定来源与延迟范围")
    start.add_argument("book")
    start.add_argument("rules", help="只含 windows 的 JSON 文件")
    step = add("extend-trace", "仅追加新到事件，保留当时能得出的判断")
    step.add_argument("book")
    step.add_argument("events", help="本次新到的事件数组")
    step.add_argument("--before", type=int, required=True, help="新的截止拍，严格递增")
    step.add_argument("--at", required=True, help="前一回执中的完整 checkpoint")
    audit = add("audit-trace", "独立重放本机归属记录，可回看已登记的某一拍")
    audit.add_argument("book")
    audit.add_argument("--check", help="核对在该时点已独立保存的检查点")
    audit.add_argument("--cut", type=int, help="只展示此前已保存的截止拍")
    audit.add_argument("--focus", help="为指定取用逐来源给出完整解释")
    audit.add_argument("--exit-lag", type=int, help="另查交货后到外部取用时的等待")
    audit.add_argument("--max-lag", type=int, help="在选中的历史上复核返还表延迟")
    audit.add_argument("--text", action="store_true", help="显示中文摘要，省略分配细节")


def show(book):
    texts = [f"归属记录 {book['seq']} · 仅供复核，不授权执行。"]
    h = book["timeline"]
    if h:
        candidate = h["candidate_history"]
        if candidate["first"] is not None:
            texts.append(
                f"整批固定来源首次只剩 {candidate['source']}，截止拍 {candidate['first']}。"
            )
        if h["first_complete_singleton"] is not None:
            texts.append(
                f"首次记录齐全且只有一个候选的截止拍 {h['first_complete_singleton']}。"
            )
        if candidate["lost"] is not None:
            texts.append(f"整批固定来源的解释在截止拍 {candidate['lost']} 不再成立。")
    texts.append("尚无已登记的观察。" if book["view"] is None else describe(book["view"]))
    return "\n".join(texts)


def _sample(book):
    start = open_trace(book, {"A": [1, 2], "B": [1, 2]})
    first = extend_trace(
        book,
        start["checkpoint"],
        [
            {"op": "take", "id": "p1", "tick": 1, "seen": 1},
            {"op": "take", "id": "p2", "tick": 2, "seen": 2},
            {"op": "release", "id": "a2", "source": "A", "tick": 3, "seen": 3},
            {"op": "release", "id": "b1", "source": "B", "tick": 3, "seen": 3},
            {"op": "close", "id": "c3", "tick": 3, "seen": 3},
        ],
        4,
    )
    confirmed = extend_trace(
        book,
        first["checkpoint"],
        [
            {"op": "release", "id": "a1", "source": "A", "tick": 2, "seen": 4},
            {"op": "seal", "id": "a4", "source": "A", "tick": 4, "seen": 4},
            {"op": "seal", "id": "b4", "source": "B", "tick": 4, "seen": 4},
            {"op": "close", "id": "c5", "tick": 5, "seen": 5},
        ],
        6,
    )
    last = extend_trace(
        book,
        confirmed["checkpoint"],
        [
            {"op": "take", "id": "p3", "tick": 6, "seen": 6},
            {"op": "release", "id": "b2", "source": "B", "tick": 7, "seen": 7},
            {"op": "seal", "id": "a8", "source": "A", "tick": 8, "seen": 8},
            {"op": "seal", "id": "b8", "source": "B", "tick": 8, "seen": 8},
            {"op": "close", "id": "c8", "tick": 8, "seen": 8},
        ],
        9,
    )
    data = inspect_trace(book, check=last["checkpoint"], focus="p1")
    return advice(
        cuts=data["cuts"],
        timeline=data["timeline"],
        at_six=inspect_trace(book, check=confirmed["checkpoint"], cut=6, focus="p1")["view"],
        at_nine=data["view"],
    )


def demo(as_json=False):
    with TemporaryDirectory() as root:
        data = _sample(Path(root) / "book")
    if as_json:
        return data
    a, b, c = data["cuts"]
    require(
        (a["state"], b["state"], b["sources"], c["state"], c["mixed_feasible"])
        == ("incomplete", "unique", ["A"], "conflict", True),
        "example disagrees with expected evidence",
    )
    return "\n".join(
        [
            "两次取用，B 的同一次返还落在两个时间范围里。",
            "第 4 拍前　记录还没收齐，A、B 都不能排除。",
            "第 6 拍前　补到了 A 的迟到记录。B 只有一次返还，不能抵两次。",
            "　　　　　假设整批只来自一条线，仅剩 A。允许逐件换线，第一件仍可能来自 B。",
            "第 9 拍前　第三次取用只有 B 能解释。整批来自同一条线的假设被推翻。",
            "　　　　　允许逐件换线时，仍有完整分配。过去的判断保留。",
            "以上只核对时间与占用条件，不能证明因果，不改变权限。",
        ]
    )


def dispatch(a):
    require(a.since is None, "trace commands do not read work checkpoints")
    if a.action == "trace-demo":
        return demo(a.json)
    if a.action == "trace":
        result = trace(
            load_json(a.case), a.before, focus=a.focus, max_lag=a.max_lag, exit_lag=a.exit_lag
        )
        return describe(result) if a.text else result
    if a.action == "open-trace":
        rules = load_json(a.rules)
        fields(rules, "windows")
        return open_trace(a.book, rules["windows"])
    if a.action == "extend-trace":
        return extend_trace(a.book, a.at, load_json(a.events), a.before)
    require(a.action == "audit-trace", "unknown trace command")
    result = inspect_trace(
        a.book, check=a.check, cut=a.cut, focus=a.focus, max_lag=a.max_lag, exit_lag=a.exit_lag
    )
    return show(result) if a.text else result
