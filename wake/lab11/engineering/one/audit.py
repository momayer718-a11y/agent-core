"""Independent finite-domain audit of the public renderer and its printed decisions."""

from collections import Counter
from itertools import combinations, permutations, product
import json
from pathlib import Path
import re

from presentation import render

STATES = {
    "todo": "未开始", "submitted": "已提交", "verified": "已核验",
    "unknown": "效果未知", "stale": "已失效", "blocked": "受阻", "conflict": "冲突",
}
NAMES = {"next": "可继续", "hold": "暂缓", "reusable": "可复用", "review": "待核验"}
SECTION = {"【" + text + "】": key for key, text in NAMES.items()}
KEYS = ("z", "a", "R.1")


def require(value, why):
    if not value:
        raise AssertionError(why)


def closure(deps):
    # Repeated set expansion. No topological order and no shared code with render.
    past = {key: set(edges) for key, edges in deps.items()}
    for pivot in deps:
        for targets in past.values():
            if pivot in targets:
                targets.update(past[pivot])
    return past


def roles(states, past):
    bad = {k for k, v in states.items() if v != "verified"}
    result = {}
    for key, status in states.items():
        if past[key] & bad or status in ("unknown", "blocked", "conflict"):
            result[key] = "hold"
        elif status == "submitted":
            result[key] = "review"
        elif status == "verified":
            result[key] = "reusable"
        else:
            result[key] = "next"
    return result


def snapshot(assignments, done):
    return {"complete": done, **{k: [i for i in assignments if assignments[i] == k] for k in NAMES}}


def reject(rows, summary):
    try:
        render(rows, summary)
    except ValueError:
        return
    raise AssertionError(("accepted an invalid projection", rows, summary))


def inspect_screen(rows, summary, screen):
    # Read the actual text including group headers, state labels, quoted fields,
    # wait lists and the first recommended action. Ignore no unparsed field.
    lines = screen.split("\n")
    require(all(line.isprintable() for line in lines), "invisible control")
    final = "已全部核验" if summary["complete"] else "尚未完成"
    require(lines[0] == f"工作交接 · 共 {len(rows)} 项 · {final}", "overall count or completion")
    require(sorted(lines[1].split("  ")) ==
            sorted(f"{v} {len(summary[k])} 项" for k, v in NAMES.items()), "counts")
    by_id = {row["id"]: row for row in rows}
    seen, details, first = {k: [] for k in NAMES}, {}, []
    headers, warnings = [], []
    group = key = None
    for line in lines[2:]:
        if not line:
            continue
        if line in SECTION:
            group = SECTION[line]
            headers.append(group)
            key = None
        elif line.startswith("下一步  "):
            first.append(line)
        elif line.startswith("注意  "):
            warnings.append(line)
        elif line.startswith("  ["):
            match = re.fullmatch(r"  \[([^\]]+)\] (.+)（([a-z]+)）  (.+)", line)
            require(match and group, "unexpected row")
            key, label, code, title = match.groups()
            require(key not in details and key in by_id, "duplicate or invented item")
            seen[group].append(key)
            require(code == by_id[key]["state"] and STATES[code] == label, "wrong state")
            require(json.loads(title) == by_id[key]["title"], "title loss")
            details[key] = {}
        else:
            require(key and line.startswith("    "), "unexpected field")
            tag, value = line[4:].split("  ", 1)
            require(tag in ("原因", "等待依赖", "处理") and tag not in details[key], "field mismatch")
            details[key][tag] = value
    require(sorted(headers) == sorted(g for g in NAMES if summary[g]), "sections")
    require(seen == {g: summary[g] for g in NAMES}, "item assignment or order")
    require(len(first) == 1, "missing or duplicate instruction")
    for key, row in by_id.items():
        info = details[key]
        require(("原因" in info) == bool(row["reason"]), "reason presence")
        if row["reason"]:
            require(json.loads(info["原因"]) == row["reason"], "reason loss")
        missing = [k for k in row["depends"] if k not in summary["reusable"]]
        require(info.get("等待依赖", "") == "、".join(f"[{k}]" for k in missing), "blocked parent")
        if missing and row["state"] == "verified":
            require("暂不复用" in info.get("处理", ""), "old verification promoted")
        if row["state"] in ("unknown", "conflict"):
            stop = "禁止重试" if row["state"] == "unknown" else "禁止覆盖"
            require(stop in info.get("处理", "") or
                    (first[0].startswith(f"下一步  [{key}]") and stop in first[0]), "no stop")
    if summary["complete"]:
        require("无待办" in first[0] and "无需重复交付" in first[0], "repeat delivery")
        return None
    choices = summary["review"] or summary["next"]
    if not choices:
        roots = [k for k in by_id if k in seen["hold"] and "等待依赖" not in details[k]]
        choices = sorted(roots, key=lambda k: ["unknown", "conflict", "blocked"].index(by_id[k]["state"]))
    active = choices[0]
    verb = {"todo": "按计划开始", "submitted": "独立核验", "unknown": "禁止重试",
            "stale": "重新检查", "blocked": "等待权限", "conflict": "禁止覆盖"}[by_id[active]["state"]]
    require(first[0].startswith(f"下一步  [{active}] ") and verb in first[0], "unsafe focus")
    for alert in warnings:
        require(("效果未知" in alert and "禁止重试" in alert) or
                ("冲突" in alert and "禁止覆盖" in alert), "unclear warning")
    return active


def weak_guard(ids, proposed, baseline):
    # Counts plus unique exhaustive ID coverage, but no dependency or state check.
    return (all(len(proposed[k]) == len(baseline[k]) for k in NAMES) and
            sorted(i for k in NAMES for i in proposed[k]) == sorted(ids))


def finite(n):
    count = Counter()
    ids = KEYS[:n]
    edges = list(permutations(ids, 2))
    for bits in product((0, 1), repeat=len(edges)):
        deps = {i: [] for i in ids}
        for (a, b), bit in zip(edges, bits):
            if bit:
                deps[a].append(b)
        past = closure(deps)
        rows = [dict(id=k, state="blocked", depends=deps[k], title="任务 " + k,
                     reason="一行说明 " + k if i % 2 == 0 else "") for i, k in enumerate(ids)]
        if any(k in past[k] for k in ids):
            reject(rows, snapshot(dict.fromkeys(ids, "hold"), False))
            count["cycles"] += 1
            continue
        count["dag"] += 1
        for assignment in product(STATES, repeat=n):
            states = dict(zip(ids, assignment))
            for row in rows:
                row["state"] = states[row["id"]]
            mapping = roles(states, past)
            done = all(v == "verified" for v in assignment)
            base = snapshot(mapping, done)
            saved = json.dumps([rows, base])
            text = render(rows, base)
            inspect_screen(rows, base, text)
            count["valid"] += 1
            count["complete"] += int(done)
            reject(rows, base | {"complete": not done})
            count["inverted"] += 1
            shallow = roles(states, {k: set(v) for k, v in deps.items()})
            if mapping != shallow:
                reject(rows, snapshot(shallow, done))
                count["shallow_error"] += 1
                for k in ids:
                    if mapping[k] != shallow[k]:
                        count["shallow_" + shallow[k]] += 1
            for key, current in mapping.items():
                reject(rows, base | {current: [i for i in base[current] if i != key]})
                reject(rows, base | {current: base[current] + [key]})
                count["missing"] += 1
                count["duplicate"] += 1
                for other in NAMES:
                    if current != other:
                        reject(rows, snapshot(mapping | {key: other}, done))
                        count["misplaced"] += 1
            for a, b in combinations(ids, 2):
                if mapping[a] == mapping[b]:
                    continue
                swapped = mapping | {a: mapping[b], b: mapping[a]}
                proposal = snapshot(swapped, done)
                require(weak_guard(ids, proposal, base), "bad count control")
                reject(rows, proposal)
                count["swaps"] += 1
                if any(states[i] == "unknown" and swapped[i] == "next" for i in (a, b)):
                    count["unknown_promoted"] += 1
            require(json.dumps([rows, base]) == saved, "input mutation")
    return count


def acceptance():
    cases = json.loads(Path("acceptance.json").read_text(encoding="utf-8"))
    screens, selected = [], []
    for pos, case in enumerate(cases, 1):
        rows, summary = case["rows"], case["summary"]
        states = {r["id"]: r["state"] for r in rows}
        past = closure({r["id"]: r["depends"] for r in rows})
        expect = snapshot(roles(states, past), set(states.values()) == {"verified"})
        require(expect == summary and len(states) == 8, "manual projection")
        text = render(rows, summary)
        selected.append(inspect_screen(rows, summary, text))
        screens.append(f"第{pos}轮 · {case['label']}\n\n" + text)
    require(selected == ["journal", "impact", "receipts", "receipts", "handoff", None, "impact"],
            "handoff actions")
    require(("\n\n".join(screens) + "\n").encode() == Path("acceptance.txt").read_bytes(),
            "changed terminal output")
    original = cases[1]["summary"]
    wrong = original | {"next": ["receipts"], "hold": ["catalog", "signals", "handoff", "terminal"]}
    require(weak_guard([r["id"] for r in cases[1]["rows"]], wrong, original), "control")
    reject(cases[1]["rows"], wrong)
    # An outdated summary paired with new rows is caught. A self-consistent
    # replay of both old inputs is indistinguishable from a current snapshot.
    reject(cases[6]["rows"], cases[5]["summary"])
    old = render(cases[5]["rows"], cases[5]["summary"])
    require("已全部核验" in old and screens[5].endswith(old), "unexpected retained state")
    return dict(focus=selected, old_consistent_snapshot="accepted",
                old_summary_new_rows="rejected", unknown_next_swap="rejected")


def run():
    by_size = [finite(n) for n in range(1, 4)]
    total = sum(by_size, Counter())
    require((total["dag"], total["cycles"], total["valid"]) == (29, 40, 8729), "domain")
    return dict(sizes=by_size, total=total, acceptance=acceptance())


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2))
