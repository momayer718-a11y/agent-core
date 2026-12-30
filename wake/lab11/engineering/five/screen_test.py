"""Cold replay and independent decoding of projected values and changed jobs."""

from itertools import permutations, product
import json
from pathlib import Path
import re
import subprocess
import sys

from pairview import render

ROOT = Path(__file__).resolve().parent
COLD = """import json,sys
sys.path.insert(0,'.')
from pairview import render
sys.stdout.write(render(json.load(sys.stdin)))
"""


def check(value, message):
    if not value:
        raise AssertionError(message)


def cold(rows):
    p = subprocess.run([sys.executable, "-B", "-I", "-S", "-X", "utf8", "-c", COLD],
                       cwd=ROOT, input=json.dumps(rows).encode(), capture_output=True, timeout=45)
    check(p.returncode == 0 and not p.stderr, "isolated rendering")
    return p.stdout.decode()


def snapshot(title, left, right):
    jobs = {}
    for side, examples in (("west", left), ("east", right)):
        for j, (old, new) in enumerate(examples):
            at = 20*len(jobs)
            key = side[0]+"."+str(j)
            jobs[key] = dict(side=side, arrival=at, need=1, limit=4,
                             base=[at, at+old-1, at+old],
                             trial=[at+new-1, at+new-1, at+new])
    return dict(title=title, jobs=jobs, rows=project(jobs))


def project(jobs):
    sides = {}
    for key, task in jobs.items():
        group = sides.setdefault(task["side"], [[], [], []])
        for index, field in enumerate(("base", "trial")):
            submit, start, end = task[field]
            check(task["arrival"] <= submit <= start and end-start == task["need"] == 1, "job")
            group[index].append(end-task["arrival"])
        if group[1][-1] > group[0][-1]:
            group[2].insert(0, key)
    return [dict(side=side, before=sum(a), after=sum(b), tail_delta=max(b)-max(a),
                 late_delta=sum(x > 4 for x in b)-sum(x > 4 for x in a), slower=c)
            for side, (a, b, c) in sides.items()]


def examples():
    cases = [
        snapshot("两方都省且没有慢单", [(5, 2), (4, 2)], [(3, 1), (3, 3)]),
        snapshot("两方都省，仍有单件受损", [(6, 3), (1, 2), (1, 2)], [(4, 2)]),
        snapshot("最慢一件变慢", [(4, 5), (4, 1), (4, 1)], [(3, 2), (3, 2)]),
        snapshot("最慢不变，超时多一件", [(5, 5), (4, 5), (4, 1)], [(4, 2)]),
        snapshot("合计下降，西方总耗时上升", [(2, 3)], [(6, 1)]),
        snapshot("门内不排队，两方从到达算都更慢", [(4, 5)], [(2, 3)]),
        snapshot("同样的耗时改在递交前等", [(3, 3), (5, 5)], [(2, 2)]),
    ]
    cases.append(dict(cases[0], title="重开第一份旧清单"))
    return cases


def read_screen(screen):
    lines = screen.splitlines()
    header = re.fullmatch(r"耗时核对 · 共 (\d+) 方", lines[0])
    check(header and len(lines) == 3+4*int(header[1]), "side count")
    check(all(w in lines[1] for w in ("原始到达", "递交前等待", "后组减前组")), "origin")
    check(all(w in lines[2] for w in ("仅核对", "不授权", "无法证明原因")), "scope")
    result = []
    for i in range(3, len(lines), 4):
        gap, totals, deltas, ids = lines[i:i+4]
        row = re.fullmatch(r"\[([^]]+)\] 总耗时  前组 (\d+) 拍 → 后组 (\d+) 拍（变化 ([-+]?\d+) 拍）", totals)
        tail = re.fullmatch(r"  最慢耗时变化  ([-+]?\d+) 拍    超时件数变化  ([-+]?\d+) 件", deltas)
        check(not gap and row and tail, "bad comparison")
        before, after = int(row[2]), int(row[3])
        check(int(row[4]) == after-before, "total direction")
        jobs = re.findall(r"\[([^]]+)\]", ids)
        check(ids == "  变慢作业  " + ("、".join("["+j+"]" for j in jobs) or "无"), "job list")
        result.append(dict(side=row[1], before=before, after=after, tail_delta=int(tail[1]),
                           late_delta=int(tail[2]), slower=jobs))
    return result


def material(cases, view):
    return "\n\n".join(e["title"]+"\n\n"+view(e["rows"]) for e in cases)+"\n"


def canonical(rows):
    return sorted([r | dict(slower=sorted(r["slower"])) for r in rows], key=lambda r: r["side"])


def run():
    cases = examples()
    check((ROOT/"cases.json").read_bytes() == (json.dumps(cases, indent=2, ensure_ascii=False)
                                                +"\n").encode(), "raw samples")
    screens = material(cases, cold)
    check((ROOT/"screens.txt").read_bytes() == screens.encode() == material(cases, render).encode(),
          "cold screens")
    restored = [read_screen(render(case["rows"])) for case in cases]
    check(restored == [canonical(project(c["jobs"])) for c in cases], "per-job comparison")
    check(restored[-1] == restored[0] != restored[-2], "old projection")
    for task in cases[5]["jobs"].values():
        check(task["trial"][2]-task["trial"][0] < task["base"][2]-task["base"][0]
              and task["trial"][2] > task["base"][2], "door example")
    states = ((0, 0, 0, 0, 0), (3, 4, 1, 0, 1), (4, 1, -3, -1, 0),
              (8, 8, -1, 1, 2), (7, 6, 0, 1, 1), (9, 7, 1, -1, 3),
              (2**80, 2**80+1, -2**76, 2**70, 2))
    count = 0
    for sides in permutations(("Z", "a", "0", "Z.1")):
        for values in product(states, repeat=4):
            rows = [dict(side=s, before=a, after=b, tail_delta=t, late_delta=h,
                         slower=[s+"_"+str(i) for i in range(k, 0, -1)])
                    for s, (a, b, t, h, k) in zip(sides, values, strict=True)]
            actual = render(rows)
            check(read_screen(actual) == canonical(rows), "decoded projection")
            check(render(canonical(rows)) == actual, "sort stability")
            count += 1
    check(count == 57624, "coverage")
    return len(cases), count


if __name__ == "__main__":
    print(run())
