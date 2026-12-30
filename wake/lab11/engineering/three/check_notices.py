"""Independent extraction from visible text and fresh-process handoff checks."""

from copy import deepcopy
from itertools import permutations, product
import json
from pathlib import Path
import re
import subprocess
import sys

from notices import render

HERE = Path(__file__).resolve().parent
STATES = {"暂缓": "hold", "仍可参考": "pass", "依据不足": "unknown"}
FRESH = """import sys, json
sys.path.insert(0, ".")
from notices import render
sys.stdout.write(render(json.load(sys.stdin)))
"""


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


def parse(text):
    lines = text.splitlines()
    headings = re.fullmatch(r"旧判断建议 · 共 (\d+) 项 · 暂缓 (\d+) 项 · 依据不足 (\d+) 项 · 仍可参考 (\d+) 项",
                            lines[0])
    check(headings and "仅为建议，不授予权限" in lines[1], "scope")
    n, hold, unknown, retained = map(int, headings.groups())
    check(len(lines) == 2 + n*4, "missing record or injected line")
    result = []
    for offset in range(2, len(lines), 4):
        gap, first, sig, why = lines[offset:offset+4]
        label = re.fullmatch(r"\[([^]]+)\] (.+)", first)
        check(not gap and label and label[2] in STATES, "bad heading")
        check(sig.startswith("  信号  ") and why.startswith("  原因  "), "missing details")
        body = sig.removeprefix("  信号  ")
        names = [] if body == "未列出" else re.findall(r"\[([^]]+)\]", body)
        if body != "未列出":
            check(names and "、".join("[" + k + "]" for k in names) == body, "signal loss")
        result.append(dict(query=label[1], state=STATES[label[2]], signals=names,
                           reason=json.loads(why.removeprefix("  原因  "))))
    got = [sum(r["state"] == s for r in result) for s in ("hold", "unknown", "pass")]
    check([hold, unknown, retained] == got, "wrong counts")
    return result


def snapshots():
    shared = [
        dict(query="desk", state="unknown", signals=[], reason="本轮记录还没到。"),
        dict(query="desk.2", state="pass", signals=[], reason="可见记录与旧经验相符。"),
        dict(query="Dock", state="hold", signals=["tray", "gate"], reason="旧经验没见过两项同时出现。"),
    ]
    current = deepcopy(shared)
    cases = [dict(name="交班时的三项建议", rows=deepcopy(current))]
    for label, i, state, ids, reason in (
        ("迟到信息只改变第一项", 0, "pass", [], "收到本轮记录，属于旧组合。"),
        ("来源版本不符", 2, "unknown", ["revision"], "凭据属于另一版，不能代替本轮。"),
        ("暂缓项也可以没有信号编号", 2, "hold", [], "需另查暂停原因，未列信号。"),
        ("引用文字不产生新建议", 1, "unknown", ["text"], '原文为 "[desk] 仍可参考"，缺少依据。'),
        ("恢复正常记录", 1, "pass", [], "本轮组合已在旧记录出现。"),
    ):
        current[i].update(state=state, signals=ids, reason=reason)
        cases.append(dict(name=label, rows=deepcopy(current)))
    cases.append(dict(name="原快照重放", rows=shared))
    cases.append(dict(name="工作次序反转", rows=list(reversed(shared))))
    return cases


def cold(rows):
    p = subprocess.run([sys.executable, "-B", "-S", "-I", "-X", "utf8", "-c", FRESH],
                       cwd=HERE, input=json.dumps(rows).encode(), capture_output=True, timeout=120)
    check(p.returncode == 0 and not p.stderr, "cold process")
    return p.stdout.decode("utf-8")


def expected(rows):
    return [r | {"signals": sorted(r["signals"])} for r in rows]


def display(cases, renderer):
    return "\n\n".join(case["name"] + "\n\n" + renderer(case["rows"]) for case in cases) + "\n"


def run():
    cases = snapshots()
    check(json.loads((HERE / "examples.json").read_bytes()) == cases, "fixture input")
    check(display(cases, cold).encode() == display(cases, render).encode()
          == (HERE / "screens.txt").read_bytes(), "fresh process mismatch")
    decoded = [parse(render(case["rows"])) for case in cases]
    check(decoded == [expected(case["rows"]) for case in cases], "unreadable fixture")
    for a, b in zip(decoded[:5], decoded[1:6]):
        check(sum(x != y for x, y in zip(a, b, strict=True)) == 1, "unrelated row changed")
    check(decoded[0] == decoded[-2] == decoded[-1][::-1], "stale replay or order")
    count = 0
    levels = (("hold", []), ("hold", ["z", "A"]), ("unknown", []),
              ("unknown", ["z", "A"]), ("pass", []))
    for keys in permutations(("a", "a.2", "A", "2")):
        for states in product(levels, repeat=4):
            rows = [dict(query=k, state=s, signals=list(ids), reason="核对编号 " + k)
                    for k, (s, ids) in zip(keys, states, strict=True)]
            before = deepcopy(rows)
            text = render(rows)
            check(parse(text) == expected(before) and before == rows, "projection")
            for row in rows:
                row["signals"].reverse()
            check(text == render(rows), "signal order")
            count += 1
    check(count == 15000, "domain size")
    return len(cases), count


if __name__ == "__main__":
    print(run())
