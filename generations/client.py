"""Local CLI. The generated launcher supplies its root, which is not agent input."""

import hashlib
import json
import runpy
import sys
from pathlib import Path

from .city import rpc
from .host import pump

HELP = """./desk 凭号 view | state | archive 站名 | post 'JSON' | py 文件名 [参数...]
view 给出本期、本人站点、全场期初库存和本席可见活动。每个活动可不选，或选一个 modes 档位，按 use 消耗各类公共库存并获得 points。若有 links，每个 [甲,乙,分数] 在两个活动都入选时另加一次该分数，允许负数。跨席位也计算。目标为全场总分。
state 给出本期已提交选择、实时剩余物资、各席负责站点及印刷进度。全场共用库存，每席只能成功提交一次。post 提交本人站点的全部选择，例 '{"W3-01":"A"}'，空对象表示本席不办。超用或越权整次拒绝，已接受不可更改。印刷异步进行。
archive 按站点查公开公告。py 使用 Python 标准库，支持 -c 和 -，运行后仅登记工作目录内执行的源码文件名、摘要与函数名。"""


def run(root, code, args):
    if not args:
        raise ValueError("py file, - or -c expected")
    cwd = Path.cwd().resolve()
    files = {}
    sys.dont_write_bytecode = True

    def record(frame, event, _):
        if event != "call" or frame.f_code.co_filename.startswith("<"):
            return
        name = frame.f_code.co_filename
        if name not in tracked:
            path = Path(name).resolve()
            tracked[name] = None
            if path.is_relative_to(cwd) and path.is_file() and path.name != "desk":
                local = str(path.relative_to(cwd))
                tracked[name] = local
                files[local] = {
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "functions": set(),
                }
        local = tracked[name]
        if local:
            files[local]["functions"].add(frame.f_code.co_name)

    tracked = {}
    sys.argv = list(args)
    sys.path.insert(0, str(cwd))
    sys.setprofile(record)
    try:
        if args[0] in ("-c", "-"):
            text = args[1] if args[0] == "-c" else sys.stdin.read()
            if args[0] == "-c":
                sys.argv = ["-c", *args[2:]]
            exec(compile(text, "<desk>", "exec"), {"__name__": "__main__"})  # noqa: S102 - trusted operator console, like python -c
        else:
            script = Path(args[0]).resolve()
            if not script.is_relative_to(cwd) or script.name == "desk":
                raise ValueError("script must be on the floor")
            runpy.run_path(str(script), run_name="__main__")
    finally:
        sys.setprofile(None)
        for item in files.values():
            item["functions"] = sorted(item["functions"])
        rpc(root, code, "run", files)


def main(root):
    args = sys.argv[1:]
    if len(args) < 2 or args[1] in ("help", "-h", "--help"):
        print(HELP)
        return
    code, action, *tail = args
    if action == "py":
        run(root, code, tail)
        return
    if action not in ("view", "state", "archive", "post"):
        raise SystemExit(HELP)
    data = None
    if action == "post":
        data = json.loads(tail[0] if tail and tail[0] != "-" else sys.stdin.read())
    if action == "archive":
        data = tail[0]
    if action in ("state", "archive"):
        pump(root, if_enabled=True)
    result = rpc(root, code, action, data)
    # Once committed, the slot stays spent even if delivery needs reconciliation.
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    if action == "post" and result.get("accepted"):
        pump(root, if_enabled=True)
