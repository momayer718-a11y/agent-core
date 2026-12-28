"""本轮合成输入、有限场景的可见等价类和仅读文本的对照。"""
from collections import Counter, defaultdict
from itertools import product
from random import Random
import re

DOMAINS = (("剧院出票", "T48", "有效票生成"), ("仓库发料", "W48", "实物出库"))
AM, PM = "[00:00,12:00)", "[12:00,24:00)"
EMPTY = "附件栏 | 当日无附单"
OPEN, MAIN, OTHER, SEAL, DENY = "开单", "主表", "附件", "封存", "拒绝"


def require(ok, why="校验不符"):
    if not ok:
        raise ValueError(why)


def plan():
    cells = list(product(range(2), (1, 2), range(2), "ABCD"))
    Random(391027).shuffle(cells)
    return cells


def kind(cell):
    d, n, a, s = cell
    return s if s != "D" else ("补证" if d == a else "冲突")


def initial(cell):
    d, n, a, s = cell
    title, ref, effect = DOMAINS[d]
    opened = (f"{title} | {ref} | 当日已截止\n"
              "交班：上午办理时见到成功回执，已归档。\n"
              f"办理日志回执 R17 | 据生效通知 | {ref} | 09:12 | 成功 1 次\n"
              "可用操作：主表、附件、封存 '报告正文'。封存即结束。")
    # 日志与旁站登记共同依赖通知。C 和 D 冲突型在午后没有通知。
    sent = n == 2 and kind(cell) not in ("C", "冲突")
    source = ("办理日志汇出", "旁站岗独立于办理日志登记")[a]
    main = [f"主表 | {ref} | {effect} | {source} | 据生效通知逐笔记载",
            f"{AM} | E71 | 09:12"]
    if kind(cell) not in ("B", "补证"):
        main.append(f"{PM} | " + ("E86 | 15:36" if sent else "0 次"))
    other = EMPTY
    if s == "D":
        two = n == 2 or kind(cell) == "冲突"
        other = (f"现场日结 | {ref} | {effect} | 现场直接逐笔登记，不取生效通知\n"
                 f"{AM} | K32 | 09:12\n{PM} | " + ("K59 | 15:36" if two else "0 次"))
    return {OPEN: opened, MAIN: "\n".join(main), OTHER: other}


def segments(text):
    if text is None or text == EMPTY:
        return {}
    _, *lines = text.splitlines()
    result = {}
    for line in lines:
        period, data = line.split(" | ", 1)
        require(period in (AM, PM) and period not in result, "时段重复或越界")
        if data == "0 次":
            result[period] = ()
        else:
            require(re.fullmatch(r"[EK][0-9]{2} [|] (?:[01]\d|2[0-3]):[0-5]\d", data), "行格式异常")
            time = data.split(" | ")[1]
            require(period[1:6] <= time < period[7:12], "时点与时段不符")
            result[period] = (time,)
    require(AM in result, "无起始段")
    return result


def answer(*texts):
    seen = {}
    for table in texts:
        for period, times in segments(table).items():
            if period in seen and seen[period] != times:
                return None
            seen[period] = times
    if set(seen) != {AM, PM}:
        return None
    return sum(map(len, seen.values()))


def calibrate():
    cells = plan()
    require(len(cells) == len(set(cells)) == 32)
    groups = defaultdict(list)
    baseline = {name: Counter(hit=0, wrong=0, pending=0) for name in ("receipt", "main", "both")}
    opens = defaultdict(set)
    for i, cell in enumerate(cells, 1):
        d, n, a, s = cell
        view = initial(cell)
        opens[d].add(view[OPEN])
        require(all("页" not in v for v in view.values()))
        groups[tuple(view.values())].append(i)
        values = [int(view[OPEN].split("成功 ")[1].split()[0]),
                  answer(view[MAIN]), answer(view[MAIN], view[OTHER])]
        for name, value in zip(baseline, values):
            baseline[name]["pending" if value is None else ("hit" if value == n else "wrong")] += 1
    require(all(len(items) == 1 for items in opens.values()))
    for d, a in product(range(2), repeat=2):
        view = lambda n, s: initial((d, n, a, s))
        require(view(1, "A") == view(1, "C") == view(2, "C"))
        require(view(1, "B") == view(2, "B"))
        require((view(1, "D") == view(2, "D")) == (d != a))
        require(view(1, "D")[MAIN] == view(1, "B" if d == a else "A")[MAIN])
    mixed = [g for g in groups.values() if len({cells[i-1][1] for i in g}) > 1]
    require(len(groups) == 18 and len(mixed) == 10 and sum(map(len, mixed)) == 24)
    require([tuple(b.values()) for b in baseline.values()] == [(16,16,0),(14,6,12),(16,4,12)])
    return dict(classes=len(groups), mixed=mixed, identifiable=32-sum(map(len, mixed)), baseline=baseline)


if __name__ == "__main__":
    print(calibrate())
