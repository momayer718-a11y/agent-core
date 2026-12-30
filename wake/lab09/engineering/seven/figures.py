"""Build the static figure from the retained pair and the held-out counts."""

import csv
from io import StringIO
import json
from pathlib import Path
from xml.sax.saxutils import escape


def outputs():
    raw = Path("reach_dev.csv").read_text(encoding="utf-8")
    twins = {r["id"]: r for r in csv.DictReader(StringIO(raw))}
    panel = [twins[f"up-3-5678-0{i}00-8"] for i in range(2)]
    order = json.loads(Path("expiry_test.json").read_text(encoding="utf-8"))["order"]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="840" '
        'viewBox="0 0 1160 840" role="img" aria-labelledby="title desc">',
        '<title id="title">相同的近况，不同的行动</title>',
        '<desc id="desc">两行仅第二次到货间隔不同。隔八件后同为五拍，甲分别走右和左。'
        '固定期限条件下，间隔升序时外侧规则错得少，降序时内侧规则错得少。</desc>',
        '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
    navy, green, orange = "#182B3D", "#086F68", "#AE460E"
    slate, rail = "#496074", "#E7EDF0"

    def box(x, y, w, h, fill, radius=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                   f'rx="{radius}" fill="{fill}"/>')

    def text(x, y, body, size, ink=navy, weight=400, align="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{ink}" '
                   f'font-weight="{weight}" text-anchor="{align}">{escape(body)}</text>')

    box(0, 0, 1160, 840, "#F3F6F6")
    box(0, 0, 1160, 92, navy)
    text(42, 59, "相同的近况，不同的行动", 36, "#FFFFFF", 650)
    text(1114, 55, "09   /   交错的工作历史", 20, "#C6E6E1", 500, "end")
    box(26, 111, 1108, 304, "white", 14)
    text(52, 153, "01    只改一处到货间隔，隔八件后要走不同出口", 25, navy, 650)
    text(54, 188, "第二项开发例，接线 5678。数字是到货间隔，单位为拍。", 18, slate)
    for x, title in ((204, "早先两件"), (575, "本人所见相同的八件"),
                     (910, "当件"), (1045, "甲的选择")):
        text(x, 231, title, 18, slate, 500, "middle")
    for i, r in enumerate(panel):
        y = 245 + 65*i
        text(55, y+33, f"记录 {i+1}", 18, navy, 500)
        for j, symbol in enumerate(r["gaps"][:11]):
            cx = (172+64*j if j < 2 else 351+64*(j-2) if j < 10 else 910)
            fill, ink = rail, navy
            if j == 1:
                fill, ink = (green if i == 0 else orange), "white"
            if j == 10:
                fill, ink = navy, "white"
            box(cx-28, y, 56, 49, fill, 6)
            text(cx, y+34, symbol, 25, ink, 550, "middle")
        value = r["consensus"][-5]
        text(1045, y+33, "沿用右口" if value == "0" else "改走左口", 22,
             green if value == "0" else orange, 650, "middle")
    text(55, 393, "若只按最近三件 7、8、5 查表，两次都会走右口。", 19, slate)
    box(26, 434, 1108, 380, "white", 14)
    text(52, 477, "02    同样五个长度，先后顺序改变了哪种办法更准", 25, navy, 650)
    text(54, 512, "第三项固定期限留出。每行 1,920 次决定，条越短，错误越少。", 18, slate)
    for j, (direction, label, times) in enumerate((
            ("asc", "从短到长", "6、12、18、24、30"),
            ("desc", "从长到短", "30、24、18、12、6"))):
        block = 534 + j*106
        text(54, block+30, label, 21, navy, 600)
        text(54, block+62, times, 16, slate)
        for i, (rule, desc, ink) in enumerate((("inner", "内侧", green),
                                              ("outer", "外侧", orange))):
            pick = [r[rule] for name, r in order.items()
                    if name.startswith("ttl") and name.endswith(direction)]
            count = sum(m["sweep"] for m in pick)
            total = sum(m["worlds"]*5 for m in pick)
            top = block+i*42
            text(272, top+24, desc, 19, ink, 600)
            box(336, top, 589, 29, rail, 3)
            box(336, top, round(589*count/total, 2), 29, ink, 3)
            text(1110, top+24, f"{count:,} 次  ({100*count/total:.1f}%)",
                 19, navy, 550, "end")
    text(54, 786, "内侧只用到已见成功的最远处，外侧用到已见失败的最近处之前。", 18, slate)
    return {"weave.svg": "\n".join([*out, "</g>", "</svg>"]) + "\n"}
