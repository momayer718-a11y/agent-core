"""Static diagrams for the first majority miss and the first cost above twice M."""

from csv import DictReader
from html import escape
from itertools import combinations
from pathlib import Path


def records(name):
    with Path(name).open(encoding="utf-8", newline="") as reader:
        yield from DictReader(reader)


INK = "#152f3c"
SLATE = "#4a6471"
TEAL = "#006e63"
RED = "#a73722"
PALE = "#b6c8cd"


def drawing():
    examples = {r["case"]: r for r in records("examples.csv")}
    miss, long = examples["majority_final"], examples["over_twice"]
    assert (int(miss["n"]), int(miss["q"]), int(miss["read"]), int(miss["hidden"])) == (5, 2, 25, 6)
    assert (int(long["n"]), int(long["q"])) == (7, 4)
    plan, = (r for r in records("walks_7a.csv")
             if r["graph"] == long["graph"] and r["q"] == long["q"])
    assert plan["main"] == "032" and plan["backups"].split(".")[1] == "3051"
    assert plan["known"].split(".")[2] == "051"
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="674" viewBox="0 0 1280 674">',
        '<title>撤销可能留在哪里，故障会让核对多走几步</title>',
        '<desc>左图三处都报第一代，仍可能漏掉写在一和二的撤销。'
        '右图点二失联，已知时只需两次尝试，走到才发现时这条路线要五次。</desc>',
        '<rect width="1280" height="674" fill="#fafbf9"/>',
        '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
    ]

    def label(x, y, value, size=21, color=INK, weight=400, align="start"):
        lines.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                     f'font-weight="{weight}" text-anchor="{align}">{escape(str(value))}</text>')

    def line(a, b, color, width=3, dashed=False):
        dash = ' stroke-dasharray="8 9"' if dashed else ""
        lines.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" '
                     f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"{dash}/>')

    def dot(x, y, style, number=None):
        edge, face = [(SLATE, "#f1f4f5"), (TEAL, "#d8f1e9"), (RED, "#fce1d9")][style]
        radius = 24 if number is not None else 10
        lines.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{face}" stroke="{edge}" '
                     'stroke-width="3"/>')
        if number is not None:
            label(x, y+8, number, 24, edge, 700, "middle")

    def graph(row, coords, failed, read):
        for k, (i, j) in enumerate(combinations(range(len(coords)), 2)):
            if (int(row["graph"]) >> k) & 1:
                stopped = failed in (i, j)
                live = read >> i & 1 and read >> j & 1
                line(coords[i], coords[j], RED if stopped else TEAL if live else PALE,
                     4 if stopped or live else 3, stopped)
        for i, (x, y) in enumerate(coords):
            dot(x, y, 2 if i == failed else (read >> i) & 1, i)

    label(44, 57, "只读到旧授权，什么时候能停？", 35, INK, 700)
    for x, title, style in ((716, "已读到第一代", 1), (940, "失联", 2), (1096, "未读", 0)):
        dot(x, 46, style)
        label(x+22, 53, title, 20, SLATE, 500)
    line((44, 87), (1236, 87), PALE, 2)
    line((622, 112), (622, 580), PALE, 2)

    label(44, 137, "读到三票，仍会漏掉撤销", 27, INK, 700)
    label(44, 175, "五点图，撤销会写在两个相邻点上。", 20, SLATE)
    graph(miss, [(260, 334), (400, 334), (536, 334), (114, 253), (114, 415)],
          int(miss["failed"]), int(miss["read"]))
    label(260, 295, "起点", 18, SLATE, 500, "middle")
    label(466, 397, "可能同时留有撤销", 18, RED, 600, "middle")
    line((400, 364), (400, 372), RED, 2)
    line((400, 372), (536, 372), RED, 2)
    line((536, 364), (536, 372), RED, 2)
    label(44, 504, "0、3、4 的回答完全相同。", 22, TEAL, 600)
    label(44, 542, "点 1 失联，点 2 无法抵达。", 20, SLATE)
    label(44, 575, "把失联点从原图删掉，会错误排除 1 与 2。", 20, SLATE)

    label(666, 137, "知道故障位置，五次尝试可减到两次", 27, INK, 700)
    label(666, 175, "七点图，撤销会写在四个连通点上。", 20, SLATE)
    graph(long, [(943, 239), (1086, 404), (800, 404), (800, 287),
                 (697, 404), (1086, 287), (1190, 404)], 2, 43)
    label(943, 298, "起点", 18, SLATE, 500, "middle")
    label(665, 489, "事先知道点 2 失联", 20, SLATE)
    label(1198, 489, long["M"]+" 次", 22, TEAL, 700, "end")
    label(665, 520, "0 → 5 → 1", 22, TEAL, 600)
    label(665, 557, "到点 3 才尝试读取点 2", 20, SLATE)
    label(1198, 557, long["A"]+" 次", 22, RED, 700, "end")
    label(665, 588, "0 → 3 → 试读 2 失败，仍在 3 → 0 → 5 → 1", 21, RED, 600)

    line((44, 612), (1236, 612), PALE, 2)
    label(44, 651, "判断时保留故障前的接线。去掉已读点后，若还有能容纳整次撤销的连通块，就不能确认旧授权仍然有效。", 20, INK, 500)
    return "\n".join(lines+["</g>", "</svg>", ""])


if __name__ == "__main__":
    print(drawing(), end="")
