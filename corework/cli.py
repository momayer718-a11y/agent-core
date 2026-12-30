"""Command line entry point. JSON to stdout, diagnostics to stderr."""

import argparse
import json
import sqlite3
import sys

from .catalog import discover
from .contract import fields, require
from .files import load_json, receipt
from .ledger import coverage
from .observations import with_previous
from .presentation import render
from .signals import suggest
from .witness import compare
from .workspace import Workspace


def parser():
    p = argparse.ArgumentParser(
        prog="core",
        allow_abbrev=False,
        description="Agent Core · 本机工作清单与交接。只记录、核对和建议，不触发业务动作。",
    )
    p.add_argument("--version", action="version", version="%(prog)s 0.7.0")
    p.add_argument("--root", default=".", help="受信任的本机工作区，默认为当前目录")
    p.add_argument("--since", help="核对外部保存的日志检查点，拒绝缺失或分叉的历史")
    commands = p.add_subparsers(dest="action", required=True)

    def add(name, help_text):
        sub = commands.add_parser(
            name, help=help_text, description=help_text, allow_abbrev=False
        )
        sub.add_argument("--root", default=argparse.SUPPRESS, help="本机工作区")
        return sub

    add("demo", "在临时副本演示一次交接、接收确认、变更与失联").add_argument(
        "--sealed", action="store_true", help="演示分段接收、中断和恢复"
    )
    add("example", "打印可保存的示例计划").add_argument(
        "--sealed", action="store_true", help="要求独立结束清单的第二版计划"
    )
    add("init", "固定工作范围和预期项目").add_argument("plan")
    add("show", "查看指定项目的输入、产物、上游与收件位置").add_argument("item")
    add("status", "读取当前状态及每项版本，输出 JSON")
    add("handoff", "显示中文交接清单").add_argument("--json", action="store_true")
    add("verify", "重读证据，全部可复用时返回 0，否则返回 1")
    sub = add("resume", "列出可接手的工作，不执行。指定一项时仅输出该项的提交票据")
    sub.add_argument("item", nargs="?")
    for action, desc in [
        ("submit", "记录本地产物与输入摘要，交给接收方核对"),
        ("review", "按当前版本记录接收方核验，未知或冲突返回 1"),
        ("invalidate", "声明一个工作项已失效，下游随之重查"),
        ("revoke", "撤销一项提交或核验授权"),
        ("grant", "以新的代次重新开放已撤销的授权"),
    ]:
        sub = add(action, desc)
        sub.add_argument("item")
        sub.add_argument("--as", dest="actor", required=True, help="宿主确认过的角色标识")
        sub.add_argument("--key", required=True, help="本次操作唯一键，原样重试只回放旧回执")
        if action == "submit":
            sub.add_argument("--ticket", required=True, help="工作开始前由 resume 取得")
        else:
            sub.add_argument("--at", type=int, required=True, help="刚核对过的日志序号 seq")
        if action in ("grant", "revoke"):
            sub.add_argument("permission", choices=["submit", "review"])
        if action in ("grant", "revoke", "invalidate"):
            sub.add_argument("--reason", required=True, help="不含隐私的单行原因")
    sub = add("receipt", "根据接收方手中的实际文件生成一份观察记录，标准输出。不会写入工作区")
    sub.add_argument("file")
    sub.add_argument("--revision", type=int, required=True)
    for arg in ("workspace", "ticket", "item", "origin", "target"):
        sub.add_argument("--" + arg, required=True)
    add("impact", "列出受影响的工作及路径").add_argument("changed", nargs="+")
    add("replay", "只读查看历史，不代表当前核验状态").add_argument("--at", type=int)
    sub = add("ledger", "按工作项编号核对原执行账本中的单个切片")
    sub.add_argument("batch")
    sub.add_argument("stage")
    sub.add_argument("--file", help="默认读取工作区内的 agent-core.sqlite")
    sub.add_argument("--revision", type=int, default=1)
    sub.add_argument("--page", type=int, default=0)
    sub = add("discover", "在已获准的目录快照中查找可试用能力")
    sub.add_argument("catalog")
    sub.add_argument("capability")
    sub = add("suggest", "从脱敏运行记录中提出待查的关联")
    sub.add_argument("traces")
    sub.add_argument(
        "--previous", action="store_true", help="按连续时间顺序，对照当拍和前一拍的关联"
    )
    add("compare", "比较完整可见的历史，返回成对观察编号").add_argument("history")
    add("explain", "比较一项工作的历次本地提交，不改依赖关系").add_argument("item")
    add("recover", "定位最先要查的依赖和缺失区间，只读").add_argument(
        "--json", action="store_true"
    )
    sub = add("collect", "接收方登记一份本机证据或结束清单，不交付产物")
    sub.add_argument("item")
    sub.add_argument("file")
    sub.add_argument("--as", dest="actor", required=True)
    sub.add_argument("--at", type=int, required=True)
    sub.add_argument("--key", required=True)
    for name, title in [
        ("part", "按接收方实际持有的文件生成一条分段记录"),
        ("seal", "由独立的接收方总数文件生成结束清单"),
    ]:
        sub = add(name, title)
        sub.add_argument("file")
        for flag in ("workspace", "ticket", "origin"):
            sub.add_argument("--" + flag, required=True)
        if name == "part":
            for flag in ("item", "target", "source", "effect"):
                sub.add_argument("--" + flag, required=True)
            for flag in ("revision", "position"):
                sub.add_argument("--" + flag, type=int, required=True)
    sub = add("routes", "列出固定延迟假设下所有可能的来源和节拍")
    sub.add_argument("trace")
    sub.add_argument("--max-lag", required=True, type=int)
    add("predict", "给定完整状态表，保留所有相容状态和下一步可能返回").add_argument("case")
    sub = add("learn", "从已结束的多次运行编译一张历史查询表")
    sub.add_argument("episodes")
    sub.add_argument("--depth", type=int, default=6)
    sub.add_argument("--min-runs", type=int, default=2)
    sub = add("select", "用早期与验证运行选择最近三拍中要保留的列")
    sub.add_argument("episodes")
    sub.add_argument("--split", type=int, required=True, help="拟合运行数，余下整条用于验证")
    sub.add_argument("--pad", required=True, nargs=2, metavar=("REQUEST", "RESPONSE"))
    sub = add("monitor", "逐拍回看新记录，标出旧建议首次失准的请求")
    sub.add_argument("table")
    sub.add_argument("episodes")
    sub = add("forecast", "用学习表给建议，可由已知模型进一步限制")
    sub.add_argument("table")
    sub.add_argument("case")
    sub.add_argument("--after", help="来自后续已完成运行的反例，停用出现过矛盾的请求")
    sub.add_argument("--assuming", help="只在所有相容解释与表一致时给建议")
    from .balancecli import register as register_balance
    from .contrastcli import register as register_contrast
    from .precedentcli import register as register_precedent
    from .tracecli import register as register_trace
    from .warning import register

    register(add)
    register_trace(add)
    register_balance(add)
    register_contrast(add)
    register_precedent(add)
    return p


def dispatch(a):
    from . import balancecli, contrastcli, precedentcli, tracecli

    op = a.action
    if op in precedentcli.COMMANDS:
        return precedentcli.dispatch(a), 0
    if op in contrastcli.COMMANDS:
        return contrastcli.dispatch(a), 0
    if op in balancecli.COMMANDS:
        return balancecli.dispatch(a), 0
    if op in tracecli.COMMANDS:
        return tracecli.dispatch(a), 0
    if op in (
        "profile",
        "watch",
        "horizon",
        "warning-demo",
        "open-book",
        "prepare",
        "advise",
        "feedback",
        "audit-book",
    ):
        from .warning import dispatch as warning_command

        return warning_command(a), 0
    if (
        op
        in (
            "demo",
            "example",
            "receipt",
            "discover",
            "suggest",
            "compare",
            "part",
            "seal",
            "routes",
            "predict",
            "learn",
            "select",
            "forecast",
            "monitor",
        )
        and a.since is not None
    ):
        raise ValueError("this tool does not read a workspace checkpoint")
    if op in ("example", "demo"):
        if a.sealed:
            from .demo import rehearsal, segmented

            return (segmented() if op == "example" else rehearsal()), 0
        from .demo import demo, example

        return (example() if op == "example" else demo()), 0
    if op == "part":
        from .evidence import part

        return part(
            a.workspace,
            a.ticket,
            a.origin,
            a.item,
            a.revision,
            a.target,
            a.source,
            a.position,
            a.effect,
            a.file,
        ), 0
    if op == "seal":
        from .evidence import seal

        return seal(a.workspace, a.ticket, a.origin, load_json(a.file)), 0
    if op == "routes":
        from .delay import routes

        return {
            "advisory": True,
            "execution_authorized": False,
            "candidates": routes(load_json(a.trace), a.max_lag),
        }, 0
    if op == "predict":
        from .residue import predict

        case = load_json(a.case)
        fields(case, "model", "starts", "history", "query")
        return {"advisory": True, "execution_authorized": False, **predict(**case)}, 0
    if op == "learn":
        from .learner import fit

        return fit(load_json(a.episodes), depth=a.depth, min_runs=a.min_runs), 0
    if op == "select":
        from .selection import select

        return select(load_json(a.episodes), a.split, a.pad), 0
    if op == "monitor":
        from .forecast import compile_table, monitor

        return monitor(compile_table(load_json(a.table)), load_json(a.episodes)), 0
    if op == "forecast":
        from .forecast import compile_table, forecast

        table = compile_table(load_json(a.table))
        assumptions = load_json(a.assuming) if a.assuming is not None else None
        if a.assuming is not None:
            require(type(assumptions) is dict, "invalid model assumptions")
        after = load_json(a.after) if a.after is not None else None
        if a.after is not None:
            require(type(after) is list, "invalid later episodes")
        return forecast(table, load_json(a.case), assumptions, after=after), 0
    if op == "receipt":
        return receipt(a.workspace, a.ticket, a.item, a.revision, a.target, a.origin, a.file), 0
    if op == "discover":
        return {
            "candidates": discover(load_json(a.catalog), a.capability),
            "advisory": True,
            "handover_authorized": False,
        }, 0
    if op == "suggest":
        rows = load_json(a.traces)
        if a.previous:
            return with_previous(rows), 0
        return {"associations": suggest(rows), "advisory": True}, 0
    if op == "compare":
        return {"observed": compare(load_json(a.history)), "advisory": True}, 0
    ws = Workspace(a.root, since=a.since)
    if op == "collect":
        return ws.commit(
            a.key,
            {
                "action": "collect",
                "item": a.item,
                "actor": a.actor,
                "at": a.at,
                "packet": load_json(a.file),
            },
        ), 0
    if op == "recover":
        from .briefing import render_recovery

        view = ws.recover()
        if a.json:
            return view, 0
        return f"{view['workspace']} · 记录 {view['seq']}\n" + render_recovery(view["rows"]), 0
    if op == "init":
        return ws.init(load_json(a.plan)), 0
    if op == "replay":
        return ws.replay(a.at), 0
    if op == "ledger":
        data = coverage(
            a.file or ws.root / "agent-core.sqlite",
            ws.replay()["planned"],
            a.batch,
            a.stage,
            a.revision,
            a.page,
        )
        return data, 0 if data["execution_covered"] else 1
    if op == "show":
        return ws.show(a.item), 0
    if op == "explain":
        return ws.explain(a.item), 0
    if op == "impact":
        return ws.impact(a.changed), 0
    if op in ("submit", "review", "invalidate", "revoke", "grant"):
        cmd = {k: v for k, v in vars(a).items() if k not in {"key", "root", "since"}}
        result = ws.commit(a.key, cmd)
        return result, int(result.get("state") in ("conflict", "unknown"))
    view = ws.status()
    if op == "resume":
        if a.item:
            require(a.item in view["tickets"], "held or already submitted, check handoff")
            return view["tickets"][a.item], 0
        return {k: view[k] for k in ("workspace", "seq", "checkpoint", "summary", "tickets")}, 0
    if op == "handoff" and not a.json:
        return f"{view['workspace']} · 记录 {view['seq']}\n" + render(
            view["rows"], view["summary"]
        ), 0
    return view, int(op == "verify" and not view["summary"]["complete"])


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result, code = dispatch(args)
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, indent=2)
        )
        return code
    except (OSError, sqlite3.Error, UnicodeError) as exc:
        print(f"core: 无法安全读取或写入本机数据 ({type(exc).__name__})", file=sys.stderr)
    except ValueError as exc:
        # Do not echo untrusted values, terminal controls or filenames in diagnostics.
        print("core:", json.dumps(str(exc), ensure_ascii=True), file=sys.stderr)
    return 2
