"""Static timing plate for the first developmental cooling gain."""

from csv import DictReader
import json
from pathlib import Path
from xml.sax.saxutils import escape


def records(name):
    with open(name+".csv", encoding="ascii", newline="") as f:
        return list(DictReader(f))


def outputs():
    case = json.loads(Path("witnesses.json").read_text(encoding="ascii"))["dev_cool"]
    info = case["case"]
    w, o = info["world"], info["offset"]
    world = records("dev_cool_work")[w]
    marks = records("pulse_dev_cool")
    base, late = (marks[48*w+16*o+m] for m in (0, 8))
    c0, c8 = (row["local"].index("2")+1 for row in (base, late))
    u = int(world["U"])
    split = int(world["F"])
    days = range(1, 25)
    errors = [i for i in days if world["Y"][i-1] != world["M"][i-1]]
    calls = list(range(4, 25, 4))
    t = min(set(calls) & set(errors))
    seen = [next(r[3] for r in case["comparisons"][key]["observations"]
                 if r[0] == 3 and r[1] == 100) for key in ("0", "8")]
    assert (w, o, split, u, c0, c8, t, seen) == (134, 2, 7, 10, 21, 12, 16, [2, 4])
    ink, muted, fog, green, red, blue = (
        "#172e43", "#526778", "#eaf0f3", "#006850", "#ac3f21", "#28547d")
    output = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="772" viewBox="0 0 1220 772">',
        '<title>同一张读数晚到两拍，认出乙的时间提前九拍</title>',
        '<desc>开发冷却世界 134，偏移 2。稠密首错第 10 拍，余 0 首错第 16 拍。'
        '仅延后第一张外部读数，选择从第 21 拍提到第 12 拍。</desc>',
        '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">']
    add = output.append

    def rect(x, y, width, h, fill, radius=0):
        add(f'<rect x="{x}" y="{y}" width="{width}" height="{h}" rx="{radius}" fill="{fill}"/>')

    def line(x1, y1, x2, y2, color, weight=1, dashed=False):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{weight}"{dash}/>')

    def txt(x, y, msg, size=16, color=ink, anchor="start", bold=False):
        add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{700 if bold else 400}">{escape(str(msg))}</text>')

    def dot(x, y, radius, color):
        add(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}"/>')

    def x(day):
        return 231+40*(day-1)

    rect(0, 0, 1220, 772, "#ffffff")
    rect(42, 35, 7, 32, green, 2)
    txt(65, 62, "首张读数晚到两拍，认出乙却提前九拍", 31, ink, bold=True)
    txt(1170, 59, f"开发冷却  /  世界 {w}  /  偏移组 {o}", 16, muted, "end")
    txt(44, 98, "只改变外部取用的第 1 张读数何时送到。第 5 拍起，两边收到的表记和值完全相同。", 19, muted)
    line(44, 120, 1170, 120, "#cbd8de")
    txt(44, 153, "发生拍", 16, muted)
    for i in days:
        txt(x(i), 153, i, 16, ink, "middle", i in (split, u, t))
    for y, key, label in ((189, "A", "甲交货"), (229, "B", "乙交货"),
                          (269, "Y", "外部实际取用"), (309, "M", "旧表预期")):
        txt(44, y+6, label, 18, ink, bold=key == "Y")
        for i, bit in enumerate(world[key], 1):
            color = (green if key == "Y" else blue) if bit == "1" else fog
            if key == "M" and i in errors:
                color = red
            rect(x(i)-17, y-16, 34, 32, color, 4)
            txt(x(i), y+6, bit, 17, "#ffffff" if bit == "1" else muted, "middle")
    txt(44, 364, "每四拍调用旧表", 18)
    line(x(1)-16, 357, x(24)+14, 357, "#d3dfe5", 2)
    for i in calls:
        dot(x(i), 357, 9, red if i == t else blue)
    for i, label, color in ((split, "首次分歧", blue), (u, "每拍首错", red), (t, "四拍一问首错", red)):
        line(x(i), 371, x(i), 389, color, 2)
        txt(x(i), 410, f"{label} {i}", 16, color, "middle", True)
    line(44, 435, 1170, 435, "#cbd8de")
    txt(44, 470, "交卷拍", 16, muted)
    for i in days:
        txt(x(i), 470, i, 16, ink, "middle", i in (u, t, c0, c8))
    for y, label, receipt, c in ((514, "原先送达", seen[0], c0), (580, "仅外部首张晚到", seen[1], c8)):
        txt(44, y+6, label, 18)
        rect(x(1)-17, y-19, 954, 38, fog, 5)
        rect(x(c)-17, y-19, 40*(25-c)-6, 38, green, 5)
        dot(x(receipt), y, 7, blue)
        txt(x(receipt)+15, y+6, f"第 {receipt} 拍收到", 16, blue, bold=True)
        txt(x(c)-5, y+6, f"第 {c} 拍起选乙", 16, "#ffffff", "start", True)
    for i in (u, t):
        line(x(i), 482, x(i), 625, red, 2, True)
    line(x(c8), 621, x(t), 621, green, 3)
    line(x(c8), 615, x(c8), 627, green, 3)
    txt((x(c8)+x(t))//2, 647, f"提前 {t-c8} 拍", 17, green, "middle", True)
    rect(44, 675, 1126, 72, "#eff7f5", 8)
    txt(66, 704, f"第 {u} 拍旧表已失准。第 {c8} 拍认出乙，赶上的是第 {t} 拍的调用。", 19, ink, bold=True)
    txt(66, 731, "延迟上界排除了错误的校时解释。若改由同负载的独立机构交货，图上所有读数仍相同。", 16, muted)
    output.extend(["</g>", "</svg>"])
    return {"clocks.svg": "\n".join(output)+"\n"}
