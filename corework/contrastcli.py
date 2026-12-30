"""CLI for a single comparison and replayable evidence cuts."""

from .contract import require
from .contrast import contrast, describe
from .contrastbook import extend_contrast, inspect_contrast, open_contrast
from .contrastdemo import demo
from .contrastscope import _review, compare_scope, declare, example, explain_scope
from .files import load_json

COMMANDS = (
    "scope-id",
    "scope-demo",
    "contrast",
    "contrast-demo",
    "open-contrast",
    "extend-contrast",
    "audit-contrast",
)


def register(add):
    identity = add("scope-id", "核对并输出本次比较应包含的范围指纹")
    identity.add_argument("scope", help="声明各方清单、时限和必要工况的 JSON 文件")
    sample = add("scope-demo", "核对两方节省的时间是否转给了第三方")
    pick = sample.add_mutually_exclusive_group()
    for part, desc in (
        ("case", "输出三方工作"),
        ("scope", "输出声明范围和条件"),
        ("json", "输出完整核对"),
    ):
        pick.add_argument("--" + part, action="store_const", const=part, dest="part", help=desc)
    direct = add("contrast", "核对两处经历、主动等待、外部收件时间和逐件代价")
    direct.add_argument("case", help="含 order 和 events 的 JSON 文件")
    test = add("contrast-demo", "演示一张迟到的凭据怎样影响对上次决定的复核")
    which = test.add_mutually_exclusive_group()
    for part, help_text in [
        ("json", "显示两个截止点的完整复核"),
        ("case", "输出 contrast 示例"),
        ("manifest", "输出 open-contrast 清单"),
        ("first", "输出第一批凭据，配合 --before 65"),
        ("late", "输出迟到的凭据，配合 --before 66"),
    ]:
        which.add_argument(
            "--" + part, action="store_const", const=part, dest="part", help=help_text
        )
    test.add_argument("--unheard", action="store_true", help="改为决定时两处都尚未收到上次结果")
    opening = add("open-contrast", "在独立目录固定两处共用的分组和到达次序")
    opening.add_argument("book", help="新目录")
    opening.add_argument("manifest", help="仅含 order 的 JSON 文件")
    extend = add("extend-contrast", "按审计收到的时间追加下一批凭据并保存检查点")
    extend.add_argument("book")
    extend.add_argument("events", help="本批 JSON 数组")
    extend.add_argument("--at", required=True, help="上次回执的完整 checkpoint")
    audit = add("audit-contrast", "核验全本，重建最近或早先登记的决定对照")
    audit.add_argument("book")
    audit.add_argument("--cut", type=int, help="已保存的截止拍，默认最近一次")
    audit.add_argument("--check", help="需核对的外存检查点，须属于所选记录或更早")
    for cmd in (direct, extend):
        cmd.add_argument("--before", required=True, type=int, help="截止拍，不含此拍收到的凭据")
    for cmd in (direct, audit):
        cmd.add_argument("--text", action="store_true", help="显示中文复核清单")
        cmd.add_argument(
            "--scope", help="声明各方清单、时限和必要工况的 JSON 文件，完整后才合计"
        )
        cmd.add_argument("--expect-scope", help="另存的范围指纹，须与 --scope 同用")
        cmd.add_argument("--focus", help="查看某件决定时已知的本方经历和凭据来源")


def dispatch(a):
    require(a.since is None, "contrast commands have separate checkpoints")
    if a.action == "scope-id":
        return declare(load_json(a.scope))
    if a.action == "scope-demo":
        case, scope = example()
        if a.part == "case":
            return case
        if a.part == "scope":
            return scope
        report = compare_scope(case, scope, 10)
        return report if a.part == "json" else explain_scope(report)
    if a.action in ("contrast", "audit-contrast"):
        require(
            a.scope is not None or a.expect_scope is None, "--expect-scope requires --scope"
        )
    if a.action == "contrast-demo":
        return demo(a.part, unheard=a.unheard)
    if a.action == "contrast":
        result = contrast(load_json(a.case), a.before, focus=a.focus)
        if a.scope is not None:
            review = _review(result, load_json(a.scope), a.expect_scope)
            return _summary(review, a.focus) if a.text else review
        return describe(result) if a.text else result
    if a.action == "open-contrast":
        return open_contrast(a.book, load_json(a.manifest))
    if a.action == "extend-contrast":
        return extend_contrast(a.book, a.at, load_json(a.events), a.before)
    require(a.action == "audit-contrast", "unknown comparison command")
    result = inspect_contrast(a.book, check=a.check, cut=a.cut, focus=a.focus)
    if a.scope is not None:
        review = _review(result["view"], load_json(a.scope), a.expect_scope)
        if a.text:
            return f"经历对照记录 {result['seq']}　另给范围复核。\n" + _summary(review, a.focus)
        return {
            **result,
            "view": review["view"],
            "scope": {k: v for k, v in review.items() if k != "view"},
        }
    if not a.text:
        return result
    summary = describe(result["view"]) if result["view"] else "已固定清单，尚无登记的截面。"
    return f"经历对照记录 {result['seq']}　仅供复核，不授权执行。\n" + summary


def _summary(report, focus):
    overview = explain_scope(report)
    if focus is not None and report["view"] is not None:
        return overview + "\n" + describe(report["view"])
    return overview
