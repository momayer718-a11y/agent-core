"""Make the two static figures from the committed records, with no other assets."""
from csv import DictReader
from html import escape
from math import cos, sin, pi, log10
from pathlib import Path
from tables import save_new

INK = "#132d3b"
MUTED = "#466372"
SOFT = "#c6d4d8"
BLUE = "#236691"
TEAL = "#077368"
ORANGE = "#ba451f"
PAPER = "#fafbf9"


class Drawing:
    def __init__(self, h, title, desc):
        self.lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="{h}" viewBox="0 0 1240 {h}">',
            f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
            f'<rect width="1240" height="{h}" fill="{PAPER}"/>',
            '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
        ]

    def text(self, x, y, label, size=20, color=INK, weight=400, anchor="start"):
        self.lines.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" '
                          f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(label))}</text>')

    def center(self, x, y, label, *args):
        self.text(x, y, label, *args, anchor="middle")

    def line(self, x, y, a, b, color=SOFT, w=2):
        self.lines.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{a:.2f}" y2="{b:.2f}" '
                          f'stroke="{color}" stroke-width="{w}" stroke-linecap="round"/>')

    def dot(self, x, y, size, color, edge="none", w=1):
        self.lines.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{size}" fill="{color}" '
                          f'stroke="{edge}" stroke-width="{w}"/>')

    def rect(self, x, y, width, height, fill):
        self.lines.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width}" '
                          f'height="{height}" fill="{fill}"/>')

    def finish(self):
        return "\n".join(self.lines+["</g>", "</svg>", ""])


def data(file):
    with Path(file).open(encoding="utf-8") as f:
        return list(DictReader(f))


def illustration():
    records = [r for r in data("intervene.csv") if r["edit"] == "1"]
    panels = [[r for r in records if int(r["initial_k"]) == k] for k in (1, 7)]
    x = next(r["input"] for r in data("prepared.csv") if r["start"] == "0"
             and r["plus"] == "1" and r["input"] == "011"+"01"*6)
    g = Drawing(840, "一个可写点，两种分段",
                "十五点同一输入。改点二的预期位，按同样顺序点七次，一段停在边三，七段返回边二。")
    g.text(48, 56, "一个可写点，两种分段", 35, INK, 700)
    g.text(48, 94, "数字是输入。两环都从顶部出发，按顺时针方向先经过点 0。", 21, MUTED)
    g.line(804, 39, 804, 62, TEAL, 6)
    g.text(820, 58, "分界", 19, TEAL, 600)
    g.dot(928, 51, 8, BLUE)
    g.text(945, 58, "起始接缝", 19, BLUE, 600)
    g.dot(1085, 51, 11, "none", ORANGE, 3)
    g.text(1104, 58, "改点 2", 19, ORANGE, 600)
    g.line(620, 142, 620, 519, SOFT, 1)
    for col, panel in enumerate(panels):
        cx, cy, radius = (312, 917)[col], 330, 153

        def loc(theta, length):
            return cx + length*sin(theta), cy - length*cos(theta)
        g.dot(cx, cy, radius, "none", SOFT, 4)
        for j, v in enumerate(x):
            theta = 2*pi*(j+0.5)/15
            a, b = loc(theta, radius)
            if j == 2:
                g.dot(a, b, 26, PAPER, ORANGE, 4)
                g.text(a+32, b+6, "点 2", 19, ORANGE, 600)
            g.dot(a, b, 19, "#e4ecef" if j != 2 else "#f8e2d5")
            g.center(a, b+7, v, 21, ORANGE if j == 2 else INK, 600)
            if int(panel[0]["M"]) >> j & 1:
                phi = 2*pi*(j+1)/15
                g.line(*loc(phi, radius+15), *loc(phi, radius+38), TEAL, 6)
        g.dot(cx, cy-radius, 8, BLUE)
        g.center(cx, cy-4, ("一段", "七段")[col], 34, INK, 700)
        g.center(cx, cy+33, ("全环 8 正 7 负", "六段平票")[col], 20, MUTED)
        if col:
            g.center(cx, cy+60, "一段 2 正 1 负", 20, MUTED)
    g.line(48, 548, 1192, 548)
    g.text(48, 592, "先翻点 2 的预期位，再按同一顺序点选", 25, INK, 600)
    g.text(1188, 592, "边 i 连接点 i 和下一点", 18, MUTED, 400, "end")
    g.rect(1082, 615, 100, 152, "#f9e9de")
    for y, lab in ((645, "选中的点"), (699, "一段的接缝边"), (753, "七段的接缝边")):
        g.text(51, y, lab, 20, MUTED, 500)
    for i in range(8):
        mid = 269+123*i
        g.center(mid, 645, "初态" if i == 0 else panels[0][i]["site"], 20, MUTED, 500)
        for col, panel in enumerate(panels):
            y = 691+54*col
            if i:
                g.line(mid-99, y, mid-24, y, ORANGE if col and i == 7 else SOFT)
            g.center(mid, y+8, panel[i]["H"], 25, ORANGE if col and i == 7 else BLUE, 600)
    g.text(48, 808, "第七拍选点 3。一段没有动作，七段从边 3 退回边 2。", 21, ORANGE, 600)
    return g.finish()


def times():
    records = [r for r in data("clocks.csv") if r["n"] == "65" and r["group"] == "3"]
    g = Drawing(842, "起点合并后仍可能逆走",
                "独立时钟的六十五点环，列出输入与初态均随机的全部十六条，横轴为对数拍数。")
    g.text(48, 54, "只剩一处能走，方向仍可能改变", 34, INK, 700)
    g.text(48, 93, "双层规则  ·  65 点环  ·  输入与控制都随机的全部 16 条  ·  横轴每格十倍", 20, MUTED)
    g.dot(57, 132, 6, BLUE)
    g.text(74, 139, "H 首次唯一", 18, BLUE, 600)
    g.line(256, 123, 256, 141, INK, 3)
    g.text(271, 139, "M 首次唯一", 18, INK, 600)
    g.dot(450, 132, 8, "none", ORANGE, 3)
    g.text(469, 139, "单 H 后最后一次逆步", 18, ORANGE, 600)
    g.rect(730, 126, 12, 12, TEAL)
    g.text(753, 139, "首次有完整重置作证的决定", 18, TEAL, 600)

    def at(v):
        return 134+142*(log10(int(v))-2)
    g.text(50, 189, "编号", 17, MUTED, 600)
    g.text(998, 189, "单 H 拍数", 17, BLUE, 600, "end")
    g.text(1190, 189, "真决定拍数", 17, TEAL, 600, "end")
    for i in range(16):
        if i % 2 == 0:
            g.rect(40, 207+33*i, 1160, 32, "#eff3f2")
    for i, label in enumerate(("100", "1 千", "1 万", "10 万", "100 万", "1000 万")):
        x = at(10**(i+2))
        g.center(x, 189, label, 17, MUTED)
        g.line(x, 202, x, 737, SOFT, 1)
    for i, r in enumerate(records):
        y = 223+33*i
        h, m, end = [at(r[k]) for k in ("first_H", "first_M", "certified")]
        g.center(68, y+6, r["run"], 18, INK, 500)
        g.line(h, y, end, y, "#91aab5", 3)
        g.dot(h, y, 5.5, BLUE)
        g.line(m, y-9, m, y+9, INK, 3)
        g.rect(end-5.5, y-5.5, 11, 11, TEAL)
        if r["last_wrong"]:
            g.dot(at(r["last_wrong"]), y, 9, "none", ORANGE, 2.8)
        g.text(998, y+6, format(int(r["first_H"]), ","), 18, BLUE, 500, "end")
        g.text(1190, y+6, format(int(r["certified"]), ","), 18, TEAL, 500, "end")
    g.text(48, 780, "第 1、8 号的最后一次逆步恰逢决定。第 15 号在 H 唯一后没有逆步。", 19, MUTED)
    g.text(48, 814, "真决定是可核验的时点，方向有时更早就已稳定。", 19, MUTED)
    return g.finish()


def outputs():
    return {"boundaries.svg": illustration(), "timing.svg": times()}


if __name__ == "__main__":
    save_new(outputs())
