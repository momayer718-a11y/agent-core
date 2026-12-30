"""Render the held-out comparison from the published scores, without dependencies."""

from csv import DictReader
from pathlib import Path
from xml.sax.saxutils import escape


def numbers():
    series = []
    with Path("test_scores.csv").open(encoding="utf-8", newline="") as f:
        data = list(DictReader(f))
    for name, title in (("tank", "平衡槽"), ("wheel", "转轮"), ("window", "短时占用")):
        def total(method, field):
            return sum(int(x[field]) for x in data if x["device"] == name and x["method"] == method)
        series.append((title, total("joint", "bad_runs"), total("joint", "early"),
                       total("backfill", "early")))
    return series


def drawing():
    navy, muted, green, clay = "#162F46", "#4A6273", "#087263", "#A9421C"
    pale, border = "#F1F5F6", "#D8E2E7"
    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="648" '
        'viewBox="0 0 1160 648" role="img" aria-labelledby="title desc">',
        '<title id="title">回填事件时间会虚增多少提前预警</title>',
        '<desc id="desc">三种留出装置在严格时点下提前标出首错的次数，与按发生时刻回填的额外次数。'
        '下方演示第十二拍到达的读数为何只能在当场用于判断。</desc>',
        '<rect width="1160" height="648" fill="#FFFFFF"/>',
        '<g font-family="PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif">',
    ]

    def label(x, y, text, size, color=navy, weight=400, anchor="start"):
        items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'font-weight="{weight}" text-anchor="{anchor}">{escape(text)}</text>')

    def box(x, y, w, h, color, radius=0):
        items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                     f'rx="{radius}" fill="{color}"/>')

    label(40, 52, "迟到记录被回填，提前预警就会被高估", 31, navy, 650)
    label(41, 90, "每种装置 2,688 条留出运行。只计请求揭示前已标出的首错，按次数比较。", 19, muted)
    box(42, 124, 18, 18, green, 3)
    label(70, 140, "依照实际到达时间", 18, green, 600)
    box(330, 124, 18, 18, clay, 3)
    label(359, 140, "按发生时间回填后多算的次数", 18, clay, 600)
    label(1115, 140, "回填后的总数", 17, muted, 500, "end")
    for n in range(0, 1201, 300):
        x = 206+round(0.64*n)
        box(x, 169, 1, 212, border)
        label(x, 406, str(n), 15, muted, 400, "middle")
    for i, (name, bad, true, fake) in enumerate(numbers()):
        y = 181+75*i
        label(42, y+15, name, 21, navy, 600)
        label(42, y+39, f"有首错 {bad:,} 条", 15, muted)
        a = round(0.64*true)
        b = round(0.64*fake)-a
        box(206, y, a, 43, green)
        box(206+a, y, b, 43, clay)
        label(206+a//2, y+29, str(true), 21, "#FFFFFF", 600, "middle")
        label(206+a+b//2, y+29, f"+{fake-true}", 21, "#FFFFFF", 600, "middle")
        label(1114, y+29, f"{fake:,}", 23, navy, 650, "end")

    box(39, 439, 1082, 181, pale, 15)
    label(62, 478, "开发例 228    第 4 轮是首次错误", 21, navy, 600)
    label(1097, 478, "证据按 seen 严格小于截止取用", 17, muted, 400, "end")
    box(77, 513, 983, 2, "#A9BCC7")
    for x, when, note, color in (
            (78, "第 11 拍", "读数产生，尚未送达", navy),
            (419, "截止 12 · 请求前", "第 12 拍才到，不能提前使用", clay),
            (788, "截止 13 · 当场", "已经到达，结果尚未揭晓", green)):
        items.append(f'<circle cx="{x}" cy="514" r="8" fill="{color}"/>')
        label(x-10, 554, when, 20, color, 600)
        label(x-10, 587, note, 18, muted)
    items.extend(["</g>", "</svg>"])
    return "\n".join(items)+"\n"


if __name__ == "__main__":
    print(drawing(), end="")
