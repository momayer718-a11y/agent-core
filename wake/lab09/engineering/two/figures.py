"""One example of a history graph. No wiring or future observations are drawn."""

from xml.sax.saxutils import escape


def drawing():
    ink, muted = "#173249", "#476072"
    blue, green = "#225B94", "#08705E"
    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="510" '
        'viewBox="0 0 1160 510" role="img" aria-labelledby="title desc">',
        '<title id="title">末叶的旧记录能替代四格沿途记录</title>',
        '<desc id="desc">旧请求依次连接 0、2、3、4、5 和 1。'
        '0 与 1 在隐藏来源 H 的两侧。查 0 到 5 时，可把前四格取奇偶，'
        '也可对最后一格取反。</desc>',
        '<rect width="1160" height="510" fill="#F7F9FA"/>',
        '<g font-family="PingFang SC,Microsoft YaHei,Noto Sans CJK SC,sans-serif">',
    ]

    def label(x, y, text, size, color=ink, weight=400, anchor="start"):
        items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'font-weight="{weight}" text-anchor="{anchor}">{escape(text)}</text>')

    def rect(x, y, w, h, color, r=10):
        items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                     f'rx="{r}" fill="{color}"/>')

    def line(x1, y1, x2, y2, color, w):
        items.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                     f'stroke="{color}" stroke-width="{w}"/>')

    rect(40, 32, 7, 34, green, 3)
    label(64, 60, "查 0 到 5，为什么末尾一格就够？", 31, ink, 650)
    label(1114, 58, "四个叶子  /  隐藏列 H", 18, muted, 500, "end")
    label(42, 101, "图中连线表示旧工作的端点对。0 与 1 已知分居 H 两侧，叶子 5 自己的来源失联。", 20, muted)
    rect(40, 131, 1080, 171, "#FFFFFF")
    x = [100, 292, 484, 676, 868, 1060]
    for i, (a, b) in enumerate(zip(x, x[1:])):
        color = blue if i < 4 else green
        mid = (a+b)//2
        line(a, 212, b, 212, color, 5)
        label(mid, 179, f"第 {i+1} 格", 18, color, 600, "middle")
        rect(mid-17, 194, 34, 36, color, 7)
        label(mid, 220, "?", 24, "#FFFFFF", 700, "middle")
    for i, pos in enumerate(x):
        color = ink if i in (0, 5) else blue
        items.append(f'<circle cx="{pos}" cy="212" r="25" fill="{color}"/>')
        label(pos, 220, "023451"[i], 23, "#FFFFFF", 600, "middle")
        label(pos, 273, ("已知 0 侧", "叶子", "叶子", "叶子", "待查末叶", "已知 1 侧")[i],
              17, muted, 500, "middle")
    for start, color, bg, title, count, detail in (
            (40, blue, "#E7F0F9", "只补沿途", "4 格", "前四格中 1 的个数为奇数，才会经过 H。"),
            (590, green, "#E0F3ED", "允许补看另一笔工作", "1 格", "第 5 格为 0，5 与 1 同侧，0 到 5 经过 H。")):
        rect(start, 322, 530, 117, bg)
        label(start+23, 366, title, 22, color, 600)
        label(start+504, 368, count, 30, color, 700, "end")
        label(start+23, 412, detail, 19, ink)
    label(42, 479, "两种读法判断的都是 0 到 5 是否经过 H。只有实际留下记录时，经过 H 才表示能读到在线副本。", 18, muted)
    items.extend(["</g>", "</svg>"])
    return "\n".join(items)+"\n"


if __name__ == "__main__":
    print(drawing(), end="")
