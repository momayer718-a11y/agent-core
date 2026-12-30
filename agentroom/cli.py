"""Entry points that keep room administration outside the MCP tool surface."""

import argparse
import json
import sqlite3
import sys

from corework.contract import require

from . import VERSION
from .clients import connection, enter, format_config
from .engine import MAX_TEXT, VIEWER, WRITES
from .example import example, pair
from .stdio import serve
from .storage import Session, advance, checkout, create, load, native


def parser():
    app = argparse.ArgumentParser(
        prog="agent-room", description="Agent Core · 跨客户端工作间", allow_abbrev=False
    )
    app.add_argument("--version", action="version", version="%(prog)s " + VERSION)
    commands = app.add_subparsers(dest="op", required=True)

    def command(name, text):
        return commands.add_parser(name, help=text, description=text, allow_abbrev=False)

    command("demo", "不接模型，在临时副本走完两人交接")
    command("template", "输出可修改的合成任务清单")
    quick = command("pair", "从标准输入创建自己的双人任务。先提交，再由对方接续交回")
    quick.add_argument("room")
    quick.add_argument("--by", required=True, help="首位参与者别名")
    quick.add_argument("--to", required=True, help="接收者别名")
    new = command("new", "从清单建立工作间，默认创建合成示例，拒绝覆盖")
    new.add_argument("room")
    new.add_argument("--plan", help="自有 JSON 清单")
    incoming = command("advance", "比对历史，仅在明确指定对方检查点时接入同源后续记录")
    incoming.add_argument("room")
    incoming.add_argument("incoming")
    incoming.add_argument("--expect", required=True)
    incoming.add_argument("--from", dest="sender", help="所有新增记录都必须写明来自指定别名")
    for name, help_text in (
        ("status", "查看所有任务及自己接下来可以处理的项目"),
        ("read", "查看单件内容和一次性操作凭据"),
        ("history", "列出版本及意见"),
        ("submit", "从标准输入提交文本"),
        ("review", "核对当前版本，从标准输入读取意见"),
        ("reopen", "撤回之前的接收，从标准输入读取原因"),
        ("checkout", "导出新副本，含全部共享历史"),
        ("native", "生成供原版 Core 复核的独立目录"),
        ("config", "输出当前身份的 MCP 配置，不修改宿主设置"),
        ("enter", "只为本次启动的客户端提供 MCP 参数"),
        ("serve", "启动绑定指定工作间和参与人的标准输入输出服务"),
    ):
        cmd = command(name, help_text)
        cmd.add_argument("room", help="本地工作间文件")
        cmd.add_argument("--since", help="必须在本历史中的已知检查点")
        if name in ("native", "checkout"):
            cmd.add_argument("destination")
            continue
        cmd.add_argument(
            "--as",
            dest="actor",
            default=VIEWER,
            required=name in WRITES or name == "serve",
            help="参与别名，observer 只读",
        )
        if name in ("config", "enter"):
            cmd.add_argument("client", choices=("codex", "claude"))
        if name in ("read", "history", *WRITES):
            cmd.add_argument("item")
        if name in WRITES:
            cmd.add_argument("--token", required=True)
        if name == "review":
            cmd.add_argument("verdict", choices=("accept", "return"))
            cmd.add_argument("--digest", required=True)
    return app


def _stdin():
    body = sys.stdin.buffer.read(MAX_TEXT * 4 + 1)
    require(len(body) <= 4 * MAX_TEXT, "input too long")
    return body.decode("utf-8")


def dispatch(a):
    op = a.op
    if op == "demo":
        from .demo import demonstration

        return demonstration()
    if op == "template":
        return example()
    if op == "pair":
        return create(a.room, pair(a.by, a.to, _stdin()))
    if op == "new":
        return create(a.room, example() if a.plan is None else load(a.plan))
    if op == "advance":
        return advance(a.room, a.incoming, a.expect, sender=a.sender)
    if op == "checkout":
        return checkout(a.room, a.destination, a.since)
    if op == "native":
        return native(a.room, a.destination, a.since)
    if op in ("config", "enter"):
        spec = connection(a.room, a.actor, a.since)
        return (format_config if op == "config" else enter)(spec, a.client)
    session = Session(a.room, a.actor, a.since)
    if op == "serve":
        return serve(session)
    args = {k: getattr(a, k) for k in ("item", "token", "digest", "verdict") if hasattr(a, k)}
    if op in WRITES:
        args["text" if op == "submit" else "feedback"] = _stdin()
    return session.call(op, args)


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        result = dispatch(a)
        if result is not None:
            rendered = (
                result
                if isinstance(result, str)
                else json.dumps(result, indent=2, ensure_ascii=False)
            )
            sys.stdout.buffer.write((rendered + "\n").encode("utf-8"))
        return 0
    except FileExistsError:
        print("已存在，未覆盖。", file=sys.stderr)
    except (OSError, UnicodeError, sqlite3.Error) as e:
        print("工作间读写失败", type(e).__name__, file=sys.stderr)
    except ValueError as e:
        print("agent-room", json.dumps(str(e), ensure_ascii=True), file=sys.stderr)
    return 2
