"""A static rendering of the first repeatable counterexample."""

from csv import DictReader
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INK, NOTE = "#132f43", "#415d70"
SUCCESS, ALERT = "#006150", "#a63819"
FONT = "system-ui, 'PingFang SC', 'Noto Sans CJK SC', sans-serif"


def read(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8") as stream:
        return list(DictReader(stream))


def figure():
    example = next(r for r in read("memory_limit") if r["necessary"] == "-1")
    ports = {(r["layout"], r["occupancy"]): r["state"] for r in read("ports")}
    rules = {r["state"]: r for r in read("classes")}
    assert example["common"] == "30" and example["separator"] == "11"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="575" '
           'viewBox="0 0 1120 575" role="img">',
           '<title>两条线各留三件，循环中的交付始终相同，连续取货却会分开</title>',
           '<desc>两行按从左到右展示四格占用，每行的第三个状态回到第一个状态。'
           '循环后从出口连续取两次，第二条线只能交一件。</desc>']

    def box(x, y, w, h, fill, r=0):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def text(x, y, label, size=18, color=INK, align="middle", weight=450):
        svg.append(f'<text font-family="{FONT}" font-size="{size}" x="{x}" y="{y}" '
                   f'text-anchor="{align}" font-weight="{weight}" fill="{color}">{label}</text>')

    def arrow(x, y):
        svg.append(f'<path d="M{x} {y}h56m-10 -9l10 9 -10 9" stroke="#668599" '
                   'fill="none" stroke-width="3" stroke-linecap="round"/>')

    def buffers(x, y, layout, stock, color):
        for j, (cap, n) in enumerate(zip(map(int, layout), map(int, stock))):
            for k in range(cap):
                box(x - 62 + 33 * j, y - 20 * k, 26, 16,
                    color if k < n else "#dbe6e9", 3)
            text(x - 49 + 33 * j, y + 47, n, 18, NOTE, weight=600)
        text(x, y + 73, ports[layout, stock], 16, NOTE)

    box(0, 0, 1120, 575, "#f1f6f8")
    text(30, 47, "循环可以无限重复，连续取货才看得出区别", 29, INK, "start", 700)
    text(30, 84, "每条线都存着三件货。深色为货物，浅色为空位。四格从左往右运送。", 18, NOTE, "start")
    for x, label in [(87, "各格容量"), (245, "循环开始"), (467, "同时收一件、交一件"),
                     (689, "空过一拍"), (956, "改成连续取两次")]:
        text(x, 134, label, 18, NOTE, weight=650)
    for n, (layout, key) in enumerate(((example["left"], "a"), (example["right"], "b"))):
        y = 214 + n * 180
        color = ("#046a7c", "#4d5899")[n]
        box(20, y - 60, 1080, 167, "#ffffff", 13)
        before = example["start_" + key]
        mid = ("1011", "2010")[n]
        after = example["end_" + key]
        assert before == after
        text(87, y + 23, layout, 24, color, weight=680)
        for col, stock in enumerate((before, mid, after)):
            buffers(245 + 222 * col, y, layout, stock, color)
        arrow(331, y)
        arrow(553, y)
        box(801, y - 38, 2, 121, "#e1eaef")
        state = ports[layout, before]
        for event, load in zip(example["common"], (mid, after)):
            r = rules[state]
            assert r["out" + event] == event and r["to" + event] == ports[layout, load]
            state = r["to" + event]
        for column in range(2):
            r = rules[state]
            ok = r["out1"] == "1"
            state = r["to1"]
            x = 894 + column * 123
            text(x, y - 3, ("第一次", "第二次")[column], 16, NOTE)
            box(x - 51, y + 15, 102, 47, "#e1f5ed" if ok else "#fbe8df", 10)
            text(x, y + 46, "交出一件" if ok else "缺一件", 18, SUCCESS if ok else ALERT, weight=650)
    text(31, 548, "两拍后各自回到起点。保留从空线更新的行为状态，能区分 S0429 和 S0441。", 18, NOTE, "start")
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    (ROOT / "loop.svg").write_text(figure(), encoding="utf-8")
