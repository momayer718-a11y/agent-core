"""Round-trip Chinese text without reading the renderer's lookup tables."""

from itertools import permutations, product
import json
from pathlib import Path
import re
import subprocess
import sys

from casebrief import render

ROOT = Path(__file__).resolve().parent
STATES = {"条件缺证": "missing", "没有先例": "unseen", "各组合都只见获益": "consistent",
          "各组合都仅见无益或受损": "opposed", "说法间分歧或未覆盖": "ambiguous",
          "同条件结论冲突": "conflict"}
SINGLE = {"前后均照旧且仅此件偏离": True, "已证实不属于单件偏离": False, "未定": None}
COLD = """import json,sys
sys.path.insert(0,'.')
from casebrief import render
sys.stdout.write(render(json.load(sys.stdin)))
"""


def check(ok, info):
    if not ok:
        raise AssertionError(info)


def read_screen(view):
    def ids(field):
        return [] if field == "无" else field.split("、")
    lines = view.splitlines()
    check("仅展示" in lines[1] and "不授权" in lines[1], "scope")
    rows = []
    for i, line in enumerate([] if lines[2:] == ["暂无工作记录"] else lines[2:], 1):
        parts = line.split("  ")
        check(len(parts) == 6, "missing column")
        tag = re.fullmatch(r"第 (\d+) 件 \[([A-Za-z0-9_.-]+)\]", parts[0])
        check(tag and int(tag[1]) == i, "position")
        labels, values = zip(*(text.split(" ", 1) for text in parts[1:]))
        check(labels == ("状态", "支持", "反面", "待核", "单件偏离"), "labels")
        state, pro, con, due, one = values
        rows.append(dict(id=tag[2], state=STATES[state], support=ids(pro), against=ids(con),
                         pending=ids(due), single=SINGLE[one]))
    check(lines[0] == f"交接复核 · 共 {len(rows)} 件", "size")
    check(rows or lines[2:] == ["暂无工作记录"], "empty")
    return rows


def cases():
    def row(name, state, pro, con, due, mark):
        return dict(id=name, state=state, support=pro, against=con, pending=due, single=mark)
    def example(title, *rows):
        return dict(title=title, rows=list(rows))
    old = row("new.4", "ambiguous", ["z.3"], [], ["A", "z.1"], None)
    return [
        example("空表"),
        example("支持已有，另两张还待核", old),
        example("后到的两张都支持，后一件也照旧",
                row("new.4", "consistent", ["z.3", "A", "z.1"], [], [], True)),
        example("后到材料形成同条件冲突，后邻仍待核",
                row("new.4", "conflict", ["z.3"], ["A", "z.1"], [], None)),
        example("条件不齐与尚无先例",
                row("z", "missing", [], [], ["b", "a"], None),
                row("A", "unseen", [], [], [], False)),
        example("只见无益，另件的不同说法不能统一",
                row("A.2", "opposed", [], ["p.2", "p.1"], [], False),
                row("A.1", "ambiguous", ["p.1"], ["p.3"], [], True)),
        example("同一编号跨列照录", row("x", "unseen", ["x", "X"], ["X", "x"], ["x"], True)),
        example("重开第一份非空表", old),
    ]


def cold(rows):
    p = subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c", COLD],
                       input=json.dumps(rows).encode(), cwd=ROOT, capture_output=True, timeout=60)
    check(p.returncode == 0 and not p.stderr, "fresh interpreter")
    return p.stdout.decode()


def material(entries, view):
    return "\n\n".join(e["title"]+"\n\n"+view(e["rows"]) for e in entries)+"\n"


def run():
    entries = cases()
    check((json.dumps(entries, ensure_ascii=False, indent=2)+"\n").encode()
          == (ROOT/"cases.json").read_bytes(), "cases")
    check(material(entries, render).encode() == material(entries, cold).encode()
          == (ROOT/"screens.txt").read_bytes(), "published screens")
    for entry in entries:
        check(read_screen(render(entry["rows"])) == entry["rows"], "round trip")
    check(entries[1]["rows"] == entries[-1]["rows"] != entries[2]["rows"], "old version")
    choices = [list(p) for n in range(3) for p in permutations(("z", "A"), n)]
    states = list(product(STATES.values(), SINGLE.values()))
    count = 0
    for u, v in product(states, repeat=2):
        for a, b, c in product(choices, repeat=3):
            rows = [dict(id="z", state=u[0], support=a, against=b, pending=c, single=u[1]),
                    dict(id="A", state=v[0], support=c, against=a, pending=b, single=v[1])]
            for seq in (rows, rows[::-1]):
                check(read_screen(render(seq)) == seq, "state, order or overlap")
                count += 1
    check(count == 81000, "small tables")
    return len(entries), count


if __name__ == "__main__":
    print(run())
