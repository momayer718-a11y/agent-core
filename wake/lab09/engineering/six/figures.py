"""Show two paired examples from the frozen passive and active paths."""

from xml.sax.saxutils import escape

from inspect_case import expand


def outputs():
    results = {}
    for case in (2, 70):
        for wire in ("shared", "split"):
            first, second = expand("test", case, wire, "one")["rounds"][5:7]
            person = first["B"]
            assert (person["arrive"], person["wait"], person["send"]) == (49, 1, 50)
            assert second["B"]["arrive"] == 60
            results[case, wire] = (first["A"]["arrive"], person["done"],
                                   second["B"]["wait"], second["B"]["done"])
    assert list(results.values()) == [(50, 54, 1, 62), (50, 51, 0, 61),
                                     (49, 51, 0, 64), (49, 51, 0, 61)]
    p = "过去一直等一拍的乙，这次早到，仍等了一拍才交"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="814" viewBox="0 0 1200 814">',
           "<title>"+p+"</title>",
           "<desc>现场 2，乙照常等就能从这一件的完成时刻看到差别。"
           "现场 70，早到的工作完成时刻相同。乙下一件放弃等待，同台时才会撞。</desc>",
           '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">']
    emit = out.append
    ink, soft = "#173447", "#476276"
    teal, rust, grid = "#006d5e", "#ab431e", "#d3e1e8"

    def text(x, y, words, size=19, fill=ink, bold=False, anchor="start"):
        emit(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
             f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(words)}</text>')

    def box(x, y, w, h, color, radius=0):
        emit(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>')

    def line(x1, y1, x2, y2, color=grid, width=1):
        emit(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
             f'stroke="{color}" stroke-width="{width}"/>')

    box(0, 0, 1200, 814, "#ffffff")
    box(46, 37, 6, 33, teal)
    text(68, 63, p, 30, bold=True)
    text(1152, 60, "二十三件留出组", 17, soft, anchor="end")
    text(46, 103, "两处乙都在第 49 拍到，第 50 拍递交。照常等待得到的结果，能告诉它下次该不该继续等吗？", 20)
    for i, (name, color) in enumerate([("门外等待", "#e8bc5d"), ("排队与接入", "#c36039"),
                                      ("实际服务", "#138471")]):
        x = 46+158*i
        box(x, 131, 22, 14, color, 2)
        text(x+30, 145, name, 16, soft)
    text(1152, 145, "图中只画乙。甲的到货只供场外核对。", 17, soft, anchor="end")
    line(46, 165, 1154, 165)
    for j, case in enumerate((2, 70)):
        top = 201+266*j
        a = results[case, "shared"][0]
        simultaneous = a == 49
        head = "两人都提前" if simultaneous else "只有乙提前"
        text(46, top, f"现场 {case}　{head}", 24, ink, True)
        text(400, top, f"甲在第 {a} 拍到", 18, soft)
        text(756, top, "乙在第 60 拍的下一次决定", 20, ink, True)
        for t in range(49, 55):
            x = 156+(t-49)*91
            text(x, top+38, str(t), 17, soft, anchor="middle")
            line(x, top+49, x, top+155)
        line(714, top+14, 714, top+163)
        for k, wire in enumerate(("shared", "split")):
            y = top+60+k*57
            _, done, wait, end = results[case, wire]
            text(46, y+21, "同台" if k == 0 else "分台", 20, ink, True)
            box(156, y, 91, 28, "#e8bc5d")
            if done > 51:
                box(247, y, (done-51)*91, 28, "#c36039")
            box(156+(done-50)*91, y, 91, 28, "#138471")
            text(166+(done-49)*91, y+21, f"{done} 完成", 17, ink, True)
            text(756, y+21, "仍等一拍" if wait else "立即交", 20, ink, True)
            text(880, y+21, f"第 {end} 拍完成", 19, soft)
            text(1148, y+21, f"用 {end-60} 拍", 20, rust if end == 64 else teal, True, "end")
        box(46, top+174, 1108, 48, "#fff1eb" if simultaneous else "#e7f5ee", 6)
        note = ("乙看到的都是第 51 拍完成。下一件都立即交，同台会比原来等一拍多花两拍。"
                if simultaneous else "第 54 拍与第 51 拍的差别来自这件普通工作。下一件尚未决定，差别就已可见。")
        text(64, top+205, note, 19, rust if simultaneous else teal, True)
    line(46, 715, 1154, 715)
    text(46, 751, "乙每次只知道自己的实际到货、等待和完成。两行接线是独立重放，现场看不到另一行。", 18, soft)
    text(46, 783, "图取自按一次早到顺利就停等的规则。每一拍都从原始到货算起。", 17, soft)
    emit("</g></svg>")
    return {"crossing.svg": "\n".join(out)+"\n"}
