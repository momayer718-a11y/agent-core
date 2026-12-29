"""Static figures from the two replayed calendars. No plotting dependencies."""
from html import escape

INK = "#132e3d"
GRAY = "#496271"
GRID = "#c9d5d9"
POS = "#007669"
NEG = "#bd492a"
PAPER = "#ffffff"


class Drawing:
    def __init__(self, width, height, title, desc):
        self.out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>',
            '<style>text{font-family:"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",'
            'sans-serif;font-variant-numeric:tabular-nums}</style>',
            f'<rect width="{width}" height="{height}" fill="{PAPER}"/>',
        ]

    def text(self, x, y, label, size=17, color=INK, weight=400, anchor="start"):
        self.out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                        f'fill="{color}" text-anchor="{anchor}">{escape(str(label))}</text>')

    def line(self, x1, y1, x2, y2, color=GRID, width=1, dashed=False):
        dash = ' stroke-dasharray="7 5"' if dashed else ''
        self.out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                        f'stroke="{color}" stroke-width="{width}"{dash}/>')

    def dot(self, x, y, r, color):
        self.out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def finish(self):
        return "\n".join(self.out + ["</svg>", ""])


def profiles_chart(profiles):
    title = "把两份相隔半圈的读数放在一起"
    desc = "第 2056 天，正负读数相隔 1024 格。隔天原表只移 257 格，改后移 1024 格，所有人同时归零。"
    g = Drawing(1100, 633, title, desc)
    g.text(36, 48, title, 30, INK, 650)
    g.text(36, 82, "每一格代表当天一对人，按 A 组编号沿圆周展开。纵轴是其中每个人的读数。", 18, GRAY)
    for x, color, label in ((854, POS, "正数"), (975, NEG, "负数")):
        g.dot(x, 40, 7, color)
        g.text(x + 16, 46, label, 18, color, 600)
    g.line(35, 103, 1065, 103)
    left, width = 269, 784
    for key, mid, name, desc, value in [
            (("old", 2056), 180, "第 2,056 天", "两表仍相同", "正负正好错开半圈"),
            (("old", 2057), 330, "第 2,057 天", "原表移 257 格", "大部分尚未抵消"),
            (("new", 2057), 480, "第 2,057 天", "调换后移 1,024 格", "逐对精确抵消")]:
        vals = profiles[key]
        assert len(vals) == 2048
        g.text(36, mid - 26, name, 21, INK, 650)
        g.text(36, mid + 6, desc, 19, POS if key[0] == "new" else INK, 600)
        g.text(36, mid + 34, value, 16, GRAY)
        g.line(left, mid, left + width, mid, "#91a4ab", 1.6)
        for tick, text in ((-60, "+0.002"), (60, "−0.002")):
            g.line(left, mid + tick, left + 9, mid + tick, GRAY)
            g.text(left - 10, mid + tick + 5, text, 14, GRAY, 400, "end")
        for quarter in (1, 2, 3):
            x = left + width * quarter / 4
            g.line(x, mid - 60, x, mid + 60, "#e0e7e9", 1, True)
        # Keep the same origin, order and vertical scale across all three rows.
        points = vals[1408:] + vals[:1408]
        assert points[:1024] == tuple(-v for v in points[1024:])
        if any(points):
            for sign, color in ((1, POS), (-1, NEG)):
                coords = []
                for j, val in enumerate(points):
                    pix = max(0, sign * val) * 30000
                    # Hundredths of a pixel, rounded with integer arithmetic.
                    height = ((pix * 100 + (1 << (key[1] - 1))) >> key[1]) / 100
                    coords.append(f'{left + width * j / 2048:.2f},{mid - sign * height:.2f}')
                g.out.append(f'<polygon points="{left},{mid} {" ".join(coords)} '
                             f'{left + width},{mid}" fill="{color}" fill-opacity=".93"/>')
        else:
            g.line(left, mid, left + width, mid, INK, 2)
            g.text(left + 0.5 * width, mid - 13, "0", 22, INK, 600, "middle")
        g.line(35, mid + 75, 1065, mid + 75)
    assert profiles["new", 2056] == profiles["old", 2056]
    assert not any(profiles["new", 2057])
    g.text(36, 587, "4,096 人，三行坐标一致。圆周从 A 组 1,408 号展开，相邻虚线相距 512 格。", 17, GRAY)
    g.text(36, 614, "两表只交换第 2,057 天与第 3,584 天的配对。最初的两人直到第 3,839 天才直接见面。", 17, GRAY)
    return g.finish()


def ten_chart(witness):
    # Order people along each alternating cycle in the union of days 4 and 5.
    days = [tuple(map(int, day)) for day in witness.split("-")]
    vals = [1, 0, -1] + [0] * 7
    for day in days[:4]:
        vals = [v + vals[j] for v, j in zip(vals, day)]
    fourth, fifth = days[3:5]
    cycles = ((3, 4, 9, 6), (0, 5, 1, 2, 8, 7))
    assert sorted(sum(cycles, ())) == list(range(10))
    title = "十人反例中，正量为什么多留了一天？"
    g = Drawing(1100, 440, title, "第四、五天的会面分别沿四人环和六人环进行，四名正数持有者只在内部换搭档。")
    g.text(36, 46, title, 29, INK, 650)
    g.text(36, 82, "圆内为人员编号，旁边是第 4 天结束时的个人读数。", 17, GRAY)
    g.line(715, 74, 757, 74, INK, 4)
    g.text(773, 81, "第 4 天", 17)
    g.line(891, 74, 933, 74, GRAY, 4, True)
    g.text(949, 81, "第 5 天", 17)
    g.line(35, 103, 1065, 103)
    positions = (((135, 194), (355, 194), (355, 328), (135, 328)),
                 ((597, 194), (780, 194), (963, 194), (963, 328), (780, 328), (597, 328)))
    for ids, coords in zip(cycles, positions):
        for j, seat in enumerate(ids):
            odd = bool(j % 2)
            k = (j + 1) % len(ids)
            assert (fifth if odd else fourth)[seat] == ids[k]
            g.line(*coords[j], *coords[k], GRAY if odd else INK, 4, odd)
        for seat, (x, y) in zip(ids, coords):
            v = vals[seat]
            color = POS if v > 0 else (NEG if v < 0 else GRAY)
            g.dot(x, y, 26, color)
            g.text(x, y + 8, seat, 23, PAPER, 650, "middle")
            label = f"{v:+d}/16".replace("-", "−") if v else "0"
            g.text(x, y - 41 if y < 260 else y + 57, label, 19, color, 600, "middle")
    g.line(478, 125, 478, 391, GRID, 1)
    g.text(245, 269, "四人合计 +5/8", 19, POS, 600, "middle")
    g.text(780, 269, "六人合计 −5/8", 19, NEG, 600, "middle")
    g.text(550, 424, "第 5 天，四人仍只在彼此之间取平均，其余六人的读数都不大于零。", 17, GRAY, 400, "middle")
    return g.finish()
