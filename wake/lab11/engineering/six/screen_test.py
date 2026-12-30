"""Check the visible summaries against a separate position calculation."""

from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys

from twoview import render

ROOT = Path(__file__).resolve().parent
COLD = """import json,sys
sys.path.insert(0,'.')
from twoview import render
sys.stdout.write(render(json.load(sys.stdin)))
"""


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def cold(rows):
    p = subprocess.run([sys.executable, "-B", "-S", "-I", "-X", "utf8", "-c", COLD],
                       input=json.dumps(rows).encode(), cwd=ROOT, capture_output=True, timeout=90)
    require(p.returncode == 0 and not p.stderr, "cold run")
    return p.stdout.decode()


def first(rows, key):
    differences = [i+1 for i, r in enumerate(rows) if r[key] is False]
    unknown = [i+1 for i, r in enumerate(rows) if r[key] is None]
    if not rows:
        return "暂无记录"
    if not differences:
        return f"尚未见不同，第 {min(unknown)} 件起有未决记录" if unknown else "逐件相同"
    ref = f"第一处已见不同在第 {min(differences)} 件"
    if unknown and min(unknown) < min(differences):
        return ref+f"，此前第 {min(unknown)} 件仍未决，最早位置未定"
    return ref+"，最早位置已确定"


def read_screen(view):
    text = view.splitlines()
    require(all(w in text[1] for w in ("仅复核", "不能证明原因", "不授权")), "scope")
    meaning = {"相同": True, "不同": False, "未决": None}
    rows = []
    pattern = (r"第 (\d+) 件 \[([A-Za-z0-9_.-]+)\]  本方经历 (相同|不同|未决)  "
               r"行动（主动等待） (相同|不同|未决)  外部收齐 (?:未决|第 (\d+) 拍)")
    for i, line in enumerate(text[4:], 1):
        row = re.fullmatch(pattern, line)
        require(row and int(row[1]) == i, "lost row")
        rows.append(dict(id=row[2], local=meaning[row[3]], action=meaning[row[4]],
                         seen=int(row[5]) if row[5] is not None else None))
    require(text[0] == f"两处决定对照 · 共 {len(rows)} 件", "row count")
    require(text[2] == "本方经历  "+first(rows, "local"), "local prefix")
    require(text[3] == "主动等待  "+first(rows, "action"), "action prefix")
    return rows


def cases():
    def scene(title, data):
        return dict(title=title, rows=[dict(id=name, local=l, action=a, seen=s)
                    for name, (l, a, s) in zip(("z", "Z.1", "2", "a"), data)])
    start = [(True, True, 7), (None, False, None), (False, None, None), (True, True, 12)]
    return [
        scene("尚无作业", []),
        scene("到货顺序与外部收齐顺序不同", start),
        scene("迟到的第二件把经历差异提前", [start[0], (False, False, 30), *start[2:]]),
        scene("另一份后续材料排除第二件的经历差异", [start[0], (True, False, 30), *start[2:]]),
        scene("两个视角同时有未决", [(None, None, 0), (False, False, None)]),
        scene("经历相同却选择不同", [(True, False, 11), (True, True, 11)]),
        scene("两个视角独立于外部时钟", [(True, None, 2**63-1), (True, True, None)]),
        scene("回放第一份非空清单", start),
    ]


def material(entries, view):
    return "\n\n".join(c["title"]+"\n\n"+view(c["rows"]) for c in entries)+"\n"


def run():
    examples = cases()
    require((json.dumps(examples, ensure_ascii=False, indent=2)+"\n").encode()
            == (ROOT/"cases.json").read_bytes(), "case material")
    require(material(examples, render).encode() == material(examples, cold).encode()
            == (ROOT/"screens.txt").read_bytes(), "cold comparison")
    for entry in examples:
        require(read_screen(render(entry["rows"])) == entry["rows"], "example")
    require(examples[1]["rows"] == examples[-1]["rows"] != examples[2]["rows"], "replay")
    clocks = (None, 0, 7, 2**63-1)
    count = 0
    for states in product((True, False, None), repeat=8):
        for t in range(8):
            ids = ("z", "2", "A", "a") if t < 4 else ("a", "A", "2", "z")
            rows = [dict(id=name, local=states[2*i], action=states[2*i+1],
                         seen=clocks[(t+i) % 4] if t < 4 else clocks[t-4])
                    for i, name in enumerate(ids)]
            view = render(rows)
            require(read_screen(view) == rows, "row order or values")
            require(render([dict(reversed(r.items())) for r in rows]) == view, "key order")
            count += 1
    require(count == 52488, "denominator")
    return len(examples), count


if __name__ == "__main__":
    print(run())
