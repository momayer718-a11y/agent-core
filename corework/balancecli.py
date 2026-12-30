"""Paired completion comparison commands with an independent local book."""

from .balance import balance, describe
from .balancebook import extend_balance, inspect_balance, open_balance
from .balancedemo import demo, example
from .contract import require
from .files import load_json
from .pairing import describe_pair, pair_balance, rejoin_balance, describe_batch

COMMANDS = (
    "pair-balance",
    "balance",
    "balance-demo",
    "open-balance",
    "extend-balance",
    "audit-balance",
)


def register(add):
    pair = add("pair-balance", "先核对两份清单和各自声明的外部条件，再比较")
    pair.add_argument("case", help="所需工况、原组与试行三部分组成的 JSON 文件")
    pair.add_argument(
        "--before", type=int, required=True, help="只使用此拍之前收到的条件和凭据"
    )
    pair.add_argument(
        "--batch", action="store_true", help="按事前条件重配两组记录，不能指定单件"
    )
    direct = add("balance", "按原始到达核对两方的整批工作和每一件的得失")
    direct.add_argument("case", help="同一份原始清单及两种做法的完成凭据")
    direct.add_argument("--before", type=int, required=True, help="只使用此拍之前收到的凭据")
    test = add("balance-demo", "在临时目录重放一次迟到的凭据和两方得失")
    which = test.add_mutually_exclusive_group()
    which.add_argument("--json", action="store_true", help="显示两次核对的详细结果")
    which.add_argument("--case", action="store_true", help="输出可保存给 balance 的八件示例")
    init = add("open-balance", "在独立目录固定原始工作清单、容量和准备条件")
    init.add_argument("book")
    init.add_argument("manifest", help="含 jobs、capacity 和可选 ready 的 JSON 文件")
    extend = add("extend-balance", "登记一批新收到的完成凭据，回执含独立检查点")
    extend.add_argument("book")
    extend.add_argument("events", help="新收凭据 JSON 数组")
    extend.add_argument("--at", required=True, help="上次回执的完整 checkpoint")
    extend.add_argument("--before", type=int, required=True, help="新截止拍，不含此拍")
    inspect = add("audit-balance", "核验全本，可回看任一已登记的截面")
    inspect.add_argument("book")
    inspect.add_argument("--check", help="在该截面或之前独立保存的检查点")
    inspect.add_argument("--cut", type=int, help="已登记的截止拍")
    for cmd in (direct, inspect, pair):
        cmd.add_argument("--text", action="store_true", help="中文摘要，省略逐件明细")
        cmd.add_argument("--focus", help="查看某件原始到达时，本方已到达和已返还的工作")


def dispatch(a):
    require(a.since is None, "balance commands use separate checkpoints")
    if a.action == "balance-demo":
        return example() if a.case else demo(a.json)
    if a.action == "pair-balance":
        if a.batch:
            require(a.focus is None, "batch comparisons do not accept a focus")
            result = rejoin_balance(load_json(a.case), a.before)
            return describe_batch(result) if a.text else result
        result = pair_balance(load_json(a.case), a.before, focus=a.focus)
        return describe_pair(result) if a.text else result
    if a.action == "balance":
        result = balance(load_json(a.case), a.before, focus=a.focus)
        return describe(result) if a.text else result
    if a.action == "open-balance":
        return open_balance(a.book, load_json(a.manifest))
    if a.action == "extend-balance":
        return extend_balance(a.book, a.at, load_json(a.events), a.before)
    require(a.action == "audit-balance", "unknown comparison command")
    result = inspect_balance(a.book, check=a.check, cut=a.cut, focus=a.focus)
    if not a.text:
        return result
    view = result["view"]
    summary = describe(view) if view else "仅固定了原始清单，没有核对结果。"
    return f"成对记录 {result['seq']}　只供复核，不授权执行。\n" + summary
