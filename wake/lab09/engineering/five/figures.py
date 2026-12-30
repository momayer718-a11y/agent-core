"""Draw two measured trials sharing the same visible local decision key."""

from csv import DictReader
from xml.sax.saxutils import escape


def rows(name):
    with open(name+".csv", encoding="ascii", newline="") as source:
        return list(DictReader(source))


def durations(trace):
    return [int(ch, 36) % 10 for ch in trace]


def outputs():
    examples = next(row for row in rows("keys") if row["stage"] == "test"
                    and int(row["turn_now"]) and int(row["direct_now"]))
    ids = [int(examples[name]) for name in ("first_case_turn", "first_case_direct")]
    hist = [tuple(map(int, s.split("-"))) for s in examples["past"].split(".")]
    t = int(examples["arrival"])
    arrivals = rows("test_arrivals")
    original = rows("test_latch")
    fork = rows("test_cut")
    assert (ids, t, len(hist)) == ([6, 4], 74, 6)
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800">',
        '<title>面对相同的六次经历，第七件应当怎么做</title>',
        '<desc>甲在第 74 拍到达。若乙同拍到达，甲扳动省三拍。若乙已先到两拍，'
        '扳动使甲多花一拍。八件总账中，两个现场扳动都能让双方改善。</desc>',
        '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">']
    add = out.append
    ink, other, blue, green, red = "#142f42", "#526574", "#315e86", "#00705b", "#af4325"
    gray, muted, tint = "#d5dfe5", "#edf2f5", "#e6f5ee"

    def text(x, y, value, size=17, fill=ink, bold=False, anchor="start"):
        add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{700 if bold else 400}">{escape(str(value))}</text>')

    def rect(x, y, w, h, fill, radius=0):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"/>')

    def line(x1, y1, x2, y2, color=gray, width=1):
        add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}"/>')

    rect(0, 0, 1200, 800, "#ffffff")
    rect(46, 35, 6, 32, green)
    text(68, 62, "相同的六次经历，第七件的最快做法却相反", 31, ink, True)
    text(1154, 59, "八件留出  /  主装置", 17, other, False, "end")
    text(46, 104, f"第 {t} 拍，甲只知道自己的新工作到了，也记得前六件何时完成。两个现场的这份记录完全相同。", 19, other)
    line(46, 129, 1154, 129)
    text(46, 167, "甲的经历", 19, ink, True)
    text(46, 210, "到达 → 完成", 16, other)
    for i, (a, d) in enumerate(hist):
        x = 202+i*158
        shade = green if i == 4 else blue if i == 5 else ink
        rect(x-12, 143, 140, 83, tint if i == 4 else "#e6eef7" if i == 5 else muted, 6)
        text(x+58, 176, f"{d-a} 拍", 23, shade, True, "middle")
        text(x+58, 208, f"{a} → {d}", 17, shade, False, "middle")
    text(46, 268, "两边的甲都会扳动换向器。上次用了 6 拍，超过本人最快 2 拍的两倍。", 20, ink, True)
    line(46, 292, 1154, 292)
    line(600, 315, 600, 686)
    for index, case in enumerate(ids):
        job, row, edited = arrivals[case], original[case], fork[case]
        assert row["who"] == "1" and row["moment"] == str(t)
        assert row["joint"] == "1"
        start_b = 72+int(job["B"][6])*int(job["gap"])
        spans = [durations(row["direct"]), durations(row["local"]), durations(edited["forced"])]
        base, turn, direct = spans
        assert [d-a for a, d in hist] == turn[:12:2] == direct[:12:2]
        x = 46+index*580
        text(x, 338, f"现场 {case}　乙在第 {start_b} 拍到达", 23, ink, True)
        text(x, 371, "乙和甲同时到" if index == 0 else "乙比甲早到两拍", 17, other)
        text(x, 409, "甲第七件耗时", 16, other)
        for y, name, dt, color in [(440, "直接交", direct[12], blue), (489, "扳一下", turn[12], green)]:
            text(x, y+7, name, 18, ink)
            rect(x+98, y-14, dt*55, 28, color, 4)
            text(x+110+dt*55, y+6, f"{dt} 拍", 18, color, True)
        delta = turn[12]-direct[12]
        text(x, 548, f"扳动后，本件{'节省' if delta < 0 else '多花'} {abs(delta)} 拍", 21,
             green if delta < 0 else red, True)
        line(x, 572, x+524, 572)
        text(x, 607, "八件合计", 18, ink, True)
        text(x+198, 607, "一直直接交", 16, other, False, "middle")
        text(x+394, 607, "按经历换向", 16, other, False, "middle")
        for s, label in enumerate(("甲", "乙")):
            y = 642+s*34
            text(x, y, label, 18)
            text(x+198, y, f"{sum(base[s::2])} 拍", 19, blue, False, "middle")
            text(x+394, y, f"{sum(turn[s::2])} 拍", 19, green, True, "middle")
    rect(46, 707, 1108, 66, tint, 7)
    text(68, 735, "两处都是双方全程改善。现场 4 的甲先多花一拍，下一件才收回代价。", 19, ink, True)
    text(68, 760, "乙的到达只供事后比较。图中所有耗时从各自原始到达算至完成，包含换向和排队。", 16, other)
    out.extend(["</g>", "</svg>"])
    return {"boundary.svg": "\n".join(out)+"\n"}
