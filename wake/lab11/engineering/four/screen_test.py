"""Extract the five states from visible output. No access to internal labels."""

import json
from itertools import permutations, product
from pathlib import Path
import re
import subprocess
import sys

from sourceview import render

HERE = Path(__file__).resolve().parent
COLD = """import json, sys
sys.path.insert(0, ".")
from sourceview import render
sys.stdout.write(render(json.load(sys.stdin)))
"""
LABEL = {"给定条件下唯一": "unique", "多个解释": "multiple", "记录未齐": "incomplete",
         "矛盾": "conflict", "暂无取用": "empty"}


def require(value, label):
    if not value:
        raise AssertionError(label)


def read_screen(text):
    rows = []
    lines = text.splitlines()
    header = re.fullmatch(r"取用来源 · 共 (\d+) 项", lines[0])
    require(header and len(lines) == 2+4*int(header[1]), "line count")
    require(all(s in lines[1] for s in ("核实假设", "无法证明因果", "不授权")), "scope")
    for i in range(2, len(lines), 4):
        gap, first, names, why = lines[i:i+4]
        m = re.fullmatch(r"\[([^]]+)\] (.+)", first)
        require(not gap and m and m[2] in LABEL, "bad status")
        require(names.startswith("  候选来源  ") and why.startswith("  原因  "), "missing detail")
        state = LABEL[m[2]]
        refs = re.findall(r"\[([^]]+)\]", names)
        if state == "incomplete":
            require("补查" in names and "唯一" not in names, "premature attribution")
        if refs:
            require("、".join("[" + s + "]" for s in refs) in names, "lost source")
        reason = json.loads(why.removeprefix("  原因  "))
        rows.append((m[1], state, refs, reason))
    return rows


def snapshots():
    events = [
        ("尚未观察到取用", "empty", [], "本时点暂无取用。"),
        ("出现取用，返还仍未到", "incomplete", [], "允许的返还时段尚未结束。"),
        ("目前仅有一处返还", "incomplete", ["east"], "西线记录尚未收齐。"),
        ("迟到的另一处也符合", "incomplete", ["west", "east"], "两处都有记录，仍未确认完整。"),
        ("记录已完整", "multiple", ["west", "east"], "两种分配均能解释当前取用。"),
        ("同一通道的后续取用排除西线", "unique", ["east"], "仅东线能覆盖整批。"),
        ("新增取用使剩余解释失效", "conflict", [], "同一返还不能重复占用。"),
    ]
    cases = []
    for title, state, refs, reason in events:
        rows = [dict(id="batch", state=state, sources=refs, reason=reason),
                dict(id="batch.2", state="incomplete", sources=["west"], reason="独立批次仍需补查。"),
                dict(id="Batch", state="empty", sources=[], reason='原文含 "[batch] 矛盾"，仅供说明。')]
        cases.append(dict(title=title, rows=rows))
    cases.append(dict(title="仅重放旧快照", rows=cases[5]["rows"]))
    return cases


def cold(rows):
    p = subprocess.run([sys.executable, "-B", "-I", "-S", "-X", "utf8", "-c", COLD],
                       cwd=HERE, input=json.dumps(rows).encode(), capture_output=True, timeout=90)
    require(p.returncode == 0 and not p.stderr, "fresh process")
    return p.stdout.decode("utf-8")


def screens(entries, view):
    return "\n\n".join(c["title"] + "\n\n" + view(c["rows"]) for c in entries) + "\n"


def decoded(rows):
    text = render(rows)
    actual = read_screen(text)
    required = [(r["id"], r["state"], sorted(r["sources"]), r["reason"]) for r in rows]
    require(actual == required, "screen mismatch")
    return actual


def check():
    cases = snapshots()
    original = (HERE / "cases.json").read_bytes()
    require((json.dumps(cases, ensure_ascii=False, indent=2)+"\n").encode() == original, "cases")
    require(screens(cases, render).encode() == screens(cases, cold).encode()
            == (HERE / "screens.txt").read_bytes(), "cold replay")
    results = [decoded(case["rows"]) for case in cases]
    require(results[5] == results[7] != results[6], "replay boundary")
    require(all(out[1:] == results[0][1:] for out in results), "unrelated changes")
    levels = (("empty", []), ("conflict", []), ("incomplete", []),
              ("incomplete", ["Z"]), ("incomplete", ["z", "Z"]), ("unique", ["Z"]),
              ("multiple", ["z", "Z"]))
    count = 0
    for order in permutations(("A", "a", "A.2", "2")):
        for values in product(levels, repeat=4):
            rows = [dict(id=k, state=s, sources=list(names), reason="核对 " + k)
                    for k, (s, names) in zip(order, values, strict=True)]
            decoded(rows)
            reversed_refs = [r | {"sources": r["sources"][::-1]} for r in rows]
            require(render(rows) == render(reversed_refs), "source order")
            count += 1
    require(count == 57624, "combinations")
    return len(cases), count


if __name__ == "__main__":
    print(check())
