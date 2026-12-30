"""Offline review, pair import and append-only handoff commands."""

from .contract import canonical, fields, require
from .files import load_json
from .guard import advice
from .precedent import VERSION, _Evidence, explain, plan_id, review
from .precedentbook import extend_book, inspect_book, open_book
from .precedentdemo import demo

COMMANDS = (
    "precedent",
    "precedent-plan",
    "precedent-demo",
    "pair-precedent",
    "open-precedent",
    "extend-precedent",
    "audit-precedent",
)


def register(add):
    plan = add("precedent-plan", "核对决定、工况与两种做法，输出问题指纹")
    plan.add_argument("plan")
    sample = add("precedent-demo", "看迟到的先例和另一个受损的工作怎样影响交班")
    choice = sample.add_mutually_exclusive_group()
    for flag, desc in (
        ("json", "两次完整复核"),
        ("case", "完整输入"),
        ("plan", "开本所需的问题清单"),
        ("first", "第一批，配合 --before 130"),
        ("late", "补件，配合 --before 131"),
        ("timeline", "I 的两次原始对照"),
        ("scope", "I 的对应范围和工况"),
    ):
        choice.add_argument(
            "--" + flag, action="store_const", const=flag, dest="part", help="输出" + desc
        )
    direct = add("precedent", "按各件当时的局部条件核对可用先例、反例与损益")
    direct.add_argument("case", help="含 plan 和 events 的 JSON 文件")
    pair = add("pair-precedent", "从一份完整的 contrast 对照和 scope 生成一条待归档的对照凭据")
    pair.add_argument("plan")
    pair.add_argument("decision", help="清单中的决定编号")
    pair.add_argument("case", help="原始两处时间线")
    pair.add_argument("scope", help="范围和两处工况")
    pair.add_argument("--ready", type=int, required=True, help="成对结果形成拍")
    pair.add_argument("--seen", type=int, required=True, help="审计实收拍")
    opening = add("open-precedent", "固定先例复核清单，创建独立本机目录")
    opening.add_argument("book")
    opening.add_argument("plan")
    extend = add("extend-precedent", "提交新一批凭据并保存截止拍")
    extend.add_argument("book")
    extend.add_argument("events", help="按实收拍排序的数组")
    extend.add_argument("--at", required=True, help="上次回执的完整 checkpoint")
    audit = add("audit-precedent", "重验整本后复原指定截止拍的先例复核")
    audit.add_argument("book")
    audit.add_argument("--cut", type=int, help="已记录的截止拍，默认最近一批")
    audit.add_argument("--check", help="须在所选记录内的外存检查点")
    for cmd in (direct, extend):
        cmd.add_argument(
            "--before", required=True, type=int, help="截止拍，不含在此拍收到的凭据"
        )
    for cmd in (direct, audit):
        cmd.add_argument("--focus", help="只详查这一件，逐一列出最小条件组合和对应证据")
        cmd.add_argument("--expect-plan", help="预先保存的完整 plan_id")
        cmd.add_argument(
            "--local-scope",
            action="store_true",
            help="配合 --focus，保留全局冲突并列出仅与这件相符的正反条件",
        )
        cmd.add_argument("--text", action="store_true", help="输出中文交班复核")


def dispatch(a):
    require(a.since is None, "precedent commands use separate checkpoints")
    if a.action == "precedent-demo":
        return demo(a.part)
    if a.action == "precedent-plan":
        return advice(schema=VERSION, plan_id=plan_id(load_json(a.plan)))
    if a.action == "pair-precedent":
        data = _Evidence(load_json(a.plan))
        scope = load_json(a.scope)
        fields(scope, "order", "limits", "primary", "required", "conditions")

        conditions = scope.pop("conditions")
        require(canonical(scope) == canonical(data.plan["scope"]), "wrong comparison scope")
        event = {
            "kind": "pair",
            "id": a.decision,
            "case": load_json(a.case),
            "conditions": conditions,
            "ready": a.ready,
            "seen": a.seen,
        }
        data.add([event])
        return event
    if a.action == "open-precedent":
        return open_book(a.book, load_json(a.plan))
    if a.action == "extend-precedent":
        return extend_book(a.book, a.at, load_json(a.events), a.before)
    if a.action == "precedent":
        result = review(
            load_json(a.case),
            a.before,
            focus=a.focus,
            expect=a.expect_plan,
            local_scope=a.local_scope,
        )
        return explain(result) if a.text else result
    audit = inspect_book(
        a.book,
        cut=a.cut,
        check=a.check,
        focus=a.focus,
        expect=a.expect_plan,
        local_scope=a.local_scope,
    )
    if not a.text:
        return audit
    lines = ["检查点 " + audit["checkpoint"], "问题指纹 " + audit["plan_id"]]
    lines.append(
        explain(audit["view"]) if audit["view"] is not None else "只有清单，尚未登记截止拍。"
    )
    return "\n".join(lines)
