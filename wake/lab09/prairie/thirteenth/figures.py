"""Static diagrams from the recorded trajectories and cost table."""
from csv import DictReader
from html import escape
from math import sin, cos, pi
from pathlib import Path
from common import new

PAPER = "#fbfbf8"
DARK = "#182d38"
NOTE = "#435f6d"
PALE = "#d0dcdf"
MUTED = "#a7b8bd"
TEAL = "#006f68"
HOT = "#aa4027"
BLUE = "#2f6095"
SHADES = ("#d6e8f7", "#fae2c8", "#ceebe2")
HUES = (BLUE, "#9d501c", TEAL)


class Art:
    def __init__(self, height, title, description):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="{height}" viewBox="0 0 1240 {height}">',
            f'<title>{escape(title)}</title><desc>{escape(description)}</desc>',
            f'<rect width="1240" height="{height}" fill="{PAPER}"/>',
            '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
        ]
        self.text(46, 56, title, 34, DARK, 700)
        self.text(47, 95, description, 20, NOTE)

    def text(self, x, y, label, size=19, color=DARK, weight=400, anchor="start"):
        self.parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" '
                          f'fill="{color}" font-weight="{weight}" text-anchor="{anchor}">'
                          f'{escape(str(label))}</text>')

    def mid(self, x, y, label, *args):
        self.text(x, y, label, *args, anchor="middle")

    def line(self, a, b, color=PALE, width=2, dash=False):
        style = ' stroke-dasharray="7 7"' if dash else ""
        self.parts.append(f'<line x1="{a[0]:.2f}" x2="{b[0]:.2f}" '
                          f'y1="{a[1]:.2f}" y2="{b[1]:.2f}" stroke="{color}" '
                          f'stroke-linecap="round" stroke-width="{width}"{style}/>')

    def arrow(self, x, y, length=50, color=MUTED):
        self.line((x, y), (x+length, y), color, 2.5)
        for offset in (-6, 6):
            self.line((x+length-9, y+offset), (x+length, y), color, 2.5)

    def dot(self, x, y, label, phase, radius=20, quiet=False):
        color = MUTED if quiet else HUES[phase]
        fill = PAPER if quiet else SHADES[phase]
        self.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" '
                          f'fill="{fill}" stroke="{color}" stroke-width="2.8"/>')
        self.mid(x, y+7, label, 21, DARK if not quiet else NOTE, 600)

    def fill(self, coords, color):
        points = " ".join(f"{x:.2f},{y:.2f}" for x, y in coords)
        self.parts.append(f'<polygon points="{points}" fill="{color}"/>')

    def finish(self):
        return "\n".join(self.parts+["</g>", "</svg>", ""])


def data(filename):
    with Path(filename).open(encoding="utf-8", newline="") as f:
        return list(DictReader(f))


def birth():
    art = Art(770, "少接触一拍，三角形从此自己走",
              "点内数字为当前状态。每点有下一色邻居才前进，顺序为 0 → 1 → 2 → 0。")
    states = {(r["schedule"], int(r["tick"])): r["state"] for r in data("switch.csv")}
    art.line((46, 169), (1194, 169))
    art.line((46, 434), (1194, 434))
    cols = (329, 583, 837, 1091)
    for t, cx in enumerate(cols):
        art.mid(cx, 147, ["起始", "第一拍后", "第二拍后", "第三拍后"][t], 21, DARK, 600)
    for case, cy in (("none", 313), ("early", 565)):
        cut = case == "early"
        ink = TEAL if cut else NOTE
        art.text(46, cy-30, "首拍断开 0—1" if cut else "所有边都保留", 23, ink, 600)
        art.text(46, cy+7, "首拍后立刻接回" if cut else "两拍后静止", 19, NOTE)
        if cut:
            art.text(46, cy+40, "三角形持续前进", 19, TEAL, 600)
        for t, cx in enumerate(cols):
            coords = [(cx-65, cy+62), (cx, cy-18), (cx+65, cy+62), (cx, cy-98)]
            if cut and t:
                art.fill(coords[:3], "#e5f4ef")
            for i, j in [(0, 1), (1, 2), (2, 0), (1, 3)]:
                lost = cut and t == 0 and (i, j) == (0, 1)
                hue = HOT if lost else (TEAL if cut and t and j != 3 else MUTED)
                art.line(coords[i], coords[j], hue, 4, lost)
            for i, ((a, b), value) in enumerate(zip(coords, states[case, t])):
                art.dot(a, b, value, int(value), 19)
                if t == 0:
                    u, v = [(0, 46), (-44, 5), (0, 46), (43, 5)][i]
                    art.mid(a+u, b+v, "点 "+str(i), 16, NOTE, 500)
            if t < 3:
                art.arrow(cx+103, cy+14, 46)
    art.line((46, 695), (1194, 695))
    art.text(46, 739, "同一条边若晚一拍再断，第三拍后全是 2，也会停下来。", 21, HOT, 600)
    return art.finish()


def overlap():
    row, = [r for r in data("starts_other.csv") if r["graph"] == "six" and r["initial"] == "012201"]
    colors = list(map(int, row["initial"]))
    adj = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (1, 4), (2, 4), (2, 5), (0, 5)]
    active = [(0, 1, 2), (0, 1, 3), (1, 2, 4), (0, 2, 5)]
    art = Art(566, "四个三角形都能单独走，却只能拆出一份",
              "四幅图是同一张六点网络。数字为点号，蓝、橙、绿代表三个状态，实线标出每次单独保留的部分。")
    art.line((46, 125), (1194, 125))
    for t, tri in enumerate(active):
        cx = 170+300*t
        coords = [(cx+x, 251+y) for x, y in
                  ((0, -67), (-56, 30), (56, 30), (-112, -67), (0, 127), (112, -67))]
        art.fill([coords[i] for i in tri], "#def2eb")
        for i, j in adj:
            lit = i in tri and j in tri
            art.line(coords[i], coords[j], TEAL if lit else PALE, 4 if lit else 2, not lit)
        for i, (x, y) in enumerate(coords):
            art.dot(x, y, i, colors[i], 18, i not in tri)
        art.mid(cx, 154, "、".join(map(str, tri)), 20, TEAL, 600)
    art.line((46, 426), (1194, 426))
    art.line((620, 452), (620, 536))
    art.text(52, 474, f'可分份数 B = {row["B"]}', 25, BLUE, 600)
    art.text(52, 514, "任意两个三角形都会共用一个点或一条边。", 20, NOTE)
    art.text(658, 474, f'最少移除 E = {row["E"]}', 25, HOT, 600)
    art.text(658, 514, "移去任一点总有一份还在。移去 0 和 1 足够。", 20, NOTE)
    return art.finish()


def launch():
    runs = [r for r in data("launch.csv") if 3*int(r["goal"]) == int(r["n"])]
    example, = [r for r in runs if (r["n"], r["rounds"]) == ("6", "2")]
    art = Art(835, "六点圈要满速，两拍只需一次圈外推动",
              "数字为当前状态。前两幅的实线是当拍保留的接触，虚线暂时关掉。末幅恢复所有边。")
    for t, state in enumerate(("start", "first", "second")):
        cx, cy = 216+402*t, 283
        points = [(cx+98*sin((i-1)*pi/3), cy-86*cos((i-1)*pi/3)) for i in range(6)]
        points.append((cx, cy-146))
        links = [(i, (i+1) % 6) for i in range(6)]+[(1, 6)]
        for j, (a, b) in enumerate(links):
            live = t == 2 or (t == 0 and j < 2) or (t == 1 and j == 6)
            c = HOT if t == 1 and j == 6 else TEAL
            art.line(points[a], points[b], c if live else PALE, 4 if live else 2.5, not live)
        for i, ((x, y), v) in enumerate(zip(points, example[state])):
            art.dot(x, y, v, int(v), 17)
            if i == 6:
                art.text(x+28, y+6, "叶点", 17, NOTE)
        art.mid(cx, 421, ("第一拍只靠圈内", "第二拍借叶点推动", "此后全圈每拍前进")[t], 22,
                HOT if t == 1 else TEAL, 600)
        if t < 2:
            art.arrow(cx+159, 270, 82)
    art.line((46, 456), (1194, 456))
    art.text(48, 502, "满速所需的最少圈外推动次数", 24, DARK, 600)
    art.text(705, 501, "只准一拍", 19, BLUE, 600)
    art.text(930, 501, "允许两拍或更久", 19, TEAL, 600)
    art.line((651, 494), (689, 494), BLUE, 4)
    art.line((876, 494), (914, 494), TEAL, 4)
    for s in (0, 10, 20, 30):
        y = 724-6*s
        art.line((97, y), (1117, y), PALE, 1.5)
        art.text(79, y+6, s, 17, NOTE, 500, "end")
    for n in (0, 15, 30, 45, 60, 75, 90):
        art.mid(97+1020*n/90, 757, n, 17, NOTE)
    art.mid(1181, 757, "点数", 17, NOTE)
    for rounds, ink in (("1", BLUE), ("2", TEAL)):
        values = [(int(r["n"]), int(r["S"])) for r in runs if r["rounds"] == rounds]
        coords = [(97+1020*n/90, 724-6*price) for n, price in values]
        for a, b in zip(coords, coords[1:]):
            art.line(a, b, ink, 3.5)
        art.text(1136, coords[-1][1]+7, values[-1][1], 23, ink, 600)
    art.text(48, 805, "90 点圈的两套构造分别关掉 90 和 165 边拍。推动次数减半，关边总量却增加。", 19, NOTE)
    return art.finish()


def outputs():
    return {"birth.svg": birth(), "overlap.svg": overlap(), "launch.svg": launch()}


if __name__ == "__main__":
    new(outputs())
