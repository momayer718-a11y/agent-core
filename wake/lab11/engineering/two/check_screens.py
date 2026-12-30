"""Synthetic host, independent parsing of visible evidence and cold-process replay."""

from itertools import groupby, permutations
from pathlib import Path
import copy
import json
import re
import subprocess
import sys

from briefing import render_recovery

HERE = Path(__file__).resolve().parent
PAGES = (("west", 1), ("east", 1), ("east", 2), ("east", 3), ("west", 2), ("north", 1))
COLD = """import sys, json
sys.path.insert(0, ".")
from briefing import render_recovery
sys.stdout.write(render_recovery(json.load(sys.stdin)))
"""


def require(value, what):
    if not value:
        raise AssertionError(what)


def row(key, title, state, roots=None, missing=None, reason=""):
    if roots is None:
        roots = [] if state == "verified" else [key]
    return dict(id=key, title=title, state=state, roots=roots, missing=missing or {}, reason=reason)


def project(arrivals):
    # Artificial host policy for this fixture alone: all six pages attest to one
    # unchanged delivery, and its ends and authority were independently checked.
    ranges = {}
    for name in ("west", "east", "north"):
        missing = sorted(i for s, i in PAGES if s == name and (s, i) not in arrivals)
        if missing:
            blocks = groupby(enumerate(missing), key=lambda pair: pair[1] - pair[0])
            ranges[name] = []
            for _, cells in blocks:
                positions = [pos for i, pos in cells]
                ranges[name].append([positions[0], positions[-1]])
    stamp = {"north": ranges.pop("north")} if "north" in ranges else {}
    pending = (["seal"] if stamp else []) + (["ack"] if ranges else [])
    return [
        row("wrap", "归档本次交付", "todo", pending or ["wrap"]),
        row("index", "整理收件索引", "todo", ["ack"] if ranges else ["index"]),
        row("ack", "核对接收侧记录", "unknown" if ranges else "verified", missing=ranges),
        row("seal", "核对独立凭据", "unknown" if stamp else "verified", missing=stamp),
        row("notes", "校对无关说明", "todo"),
    ]


def fixtures():
    cases = []

    def add(label, rows):
        cases.append(dict(label=label, rows=rows))

    add("两处根阻塞，说明仍可校对", project([("east", 2), ("west", 1)]))
    add("收件已核实，归档仍等另一份凭据", project(PAGES[:-1]))
    add("同一版本的最后一条迟到记录已核实", project(PAGES))
    add("重复读取同一凭据", project(PAGES + (PAGES[-1],)))
    for label, state, reason in (
        ("记录齐全但没有匹配效果", "unknown", "同一交付仍无匹配的结果"),
        ("重复作用", "conflict", "查到两个不同效果"),
        ("收件处不符", "conflict", "目标与约定不符"),
        ("授权失效", "blocked", "本轮读取权限已撤回"),
        ("版本切换", "stale", "旧版核验不能用于新版"),
        ("独立复核未完成", "submitted", "收件凭据已交，等待独立核验"),
    ):
        rows = project([("north", 1)])
        rows[2] = row("ack", "核对接收侧记录", state, reason=reason)
        add(label, rows)
    return cases


def snapshot(cases, cold=False):
    outputs = []
    for i, entry in enumerate(cases, 1):
        if cold:
            child = subprocess.run(
                [sys.executable, "-B", "-S", "-I", "-X", "utf8", "-c", COLD], cwd=HERE,
                input=json.dumps(entry["rows"]).encode(), capture_output=True, timeout=60,
            )
            require(child.returncode == 0 and not child.stderr, "cold host error")
            view = child.stdout.decode("utf-8")
        else:
            view = render_recovery(entry["rows"])
        outputs.append(f"现场 {i} · {entry['label']}\n\n" + view)
    return "\n\n".join(outputs) + "\n"


def get_ids(line):
    return re.findall(r"\[([a-z]+)\]", line)


def parse(text):
    lines = text.splitlines()
    require(lines[1].startswith("下一步  ") and lines[2].startswith("可继续  "), "directions")
    require("同一版本核对" in lines[3] and "禁止重发" in lines[3], "safety")
    waits, gaps, order, states = {}, set(), [], {}
    for s in lines[4:]:
        if s.startswith("["):
            key, = get_ids(s)
            order.append(key)
            states[key] = s.split("（", 1)[1].split("）", 1)[0]
        elif s.startswith("  等待上游  "):
            require(key not in waits, "duplicate wait list")
            waits[key] = get_ids(s)
        elif s.startswith("  缺页  来源 "):
            match = re.fullmatch(r"  缺页  来源 \[([a-z]+)\] (.+)", s)
            require(match, "gap label")
            for span in match[2].split("、"):
                pair = re.fullmatch(r"第 (\d+)(?:-(\d+))? 条", span)
                require(pair, "gap syntax")
                first, last = int(pair[1]), int(pair[2] or pair[1])
                require(1 <= first <= last <= 3, "toy gap range")
                for pos in range(first, last + 1):
                    ref = key, match[1], pos
                    require(ref not in gaps, "gap printed twice")
                    gaps.add(ref)
    return get_ids(lines[1])[0], get_ids(lines[2]), waits, gaps, order, states


def inspect(rows, absent):
    # The expectation uses literal missing positions, never the production ranges.
    order = [r["id"] for r in rows]
    expected = {("seal" if s == "north" else "ack", s, i) for s, i in absent}
    roots = {key for key, _, _ in expected}
    waiting = {}
    if roots:
        waiting["wrap"] = sorted(roots)
    if "ack" in roots:
        waiting["index"] = ["ack"]
    free = {"notes", "index", "wrap"} - set(waiting)
    states = {k: ("unknown" if k in roots else "verified") if k in ("seal", "ack")
              else "todo" for k in order}
    focus = next(k for k in order if k in (roots or free))
    text = render_recovery(rows)
    require(parse(text) == (focus, sorted(free), waiting, expected, order, states), "projection")
    return text


def check():
    cases = fixtures()
    require(cases == json.loads((HERE / "cases.json").read_text(encoding="utf-8")), "inputs")
    frozen = (HERE / "screens.txt").read_bytes()
    require(snapshot(cases).encode() == frozen == snapshot(cases, cold=True).encode(), "cold replay")
    require(cases[2]["rows"] == cases[3]["rows"], "repeated evidence")
    for entry in cases[4:]:
        first, available, waits, gaps, _, states = parse(render_recovery(entry["rows"]))
        action = states["ack"]
        require(waits == {"index": ["ack"], "wrap": ["ack"]} and not gaps, "local failure")
        require(available == (["ack", "notes"] if action == "stale" else ["notes"]), "independence")
        require(first == ("notes" if action == "blocked" else "ack"), "scope")
    steps = 0
    for sequence in permutations(PAGES):
        for cut in range(len(sequence) + 1):
            prefix = sequence[:cut]
            rows = project(prefix)
            original = copy.deepcopy(rows)
            text = inspect(rows, sequence[cut:])
            replay = project(prefix + prefix)
            require(rows == original == replay, "mutation or duplicate delivery")
            for r in replay:
                r["missing"] = dict(reversed(r["missing"].items()))
                r["roots"].reverse()
            require(text == render_recovery(replay), "order instability")
            steps += 1
    reshuffled = 0
    for mask in range(1 << len(PAGES)):
        seen = {p for i, p in enumerate(PAGES) if mask >> i & 1}
        for order in permutations(project(seen)):
            inspect(list(order), set(PAGES) - seen)
            reshuffled += 1
    require((steps, reshuffled) == (5040, 7680), "domain")
    return dict(prefixes=steps, reordered=reshuffled, fresh=len(cases))


if __name__ == "__main__":
    print(check())
