"""One recorded episode. Static SVG uses only elementary shapes and text."""
from html import escape
from punch import Belt


def diagram():
    w, h = 1120, 665
    ink, dark, gray = '#122e3a', '#00675e', '#516674'
    amber, rust, paper = '#e09223', '#a73720', '#fbfbf8'
    shapes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
        '<title id="title">冲头离手时的两次落空</title>',
        '<desc id="desc">初始向左一片。雨按左左右循环。第 2、4 拍扩带，'
        '第 5、6 拍只翻面。第 7 拍，队首从左到右是左右左，从此接满。</desc>',
        '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">'
    ]

    def rect(x, y, width, height, fill, radius=0):
        shapes.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                      f'rx="{radius}" fill="{fill}"/>')

    def label(x, y, s, size=20, fill=ink, bold=500, anchor='start'):
        shapes.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
                      f'font-weight="{bold}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def ring(x, y):
        shapes.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{amber}" '
                      'stroke="#ffffff" stroke-width="2.5"/>')

    rect(0, 0, w, h, paper)
    rect(40, 37, 6, 69, dark, 3)
    label(65, 61, '连续两次落空，为什么不再加片？', 34, ink, 700)
    label(66, 100, '雨按左、左、右循环。起初只有一片向左，前两拍都接到。', 21, gray)
    ring(856, 54)
    label(874, 61, '冲头搭在这片上', 19, ink)
    label(848, 99, '每列队首都在左边', 19, gray)
    rect(41, 135, 1038, 370, '#ffffff', 14)
    rect(631, 145, 285, 349, '#fff1e8', 12)
    rect(924, 145, 145, 349, '#e0f2ed', 12)
    for y in (203, 287, 348, 398, 448):
        rect(59, y, 992, 1, '#d7e2e1')
    for y, text in [(183, '拍号'), (253, '出发前'), (327, '冲头'), (382, '先发车'),
                    (432, '后落货'), (481, '回程')]:
        label(64, y, text, 20, gray, 600)
    belt = Belt('0', 'rear')
    names = {'0': '左', '1': '右'}
    for t in range(8):
        before = tuple(belt.queue)
        x = belt.launch()
        state = '归位' if '*' in before[0] else '在手' if belt.dock else '途中'
        rain = '001'[t % 3]
        lost = x != rain
        more = belt.receive(lost)
        if t < 2:
            continue
        cx = 255+(t-2)*148
        label(cx, 185, t, 27, ink, 700, 'middle')
        for i, token in enumerate(before):
            u = cx+(2*i-len(before)+1)*20
            rect(u-17, 226, 34, 40, ink if not i else '#d4e3e7', 6)
            label(u, 254, names[token[0]], 21, 'white' if not i else ink, 600, 'middle')
            if '*' in token:
                ring(u+13, 226)
        label(cx, 328, state, 20, dark if state != '途中' else gray, 600, 'middle')
        label(cx, 383, names[x], 23, ink, 600, 'middle')
        label(cx, 433, names[rain], 23, rust if lost else dark, 600, 'middle')
        label(cx, 482, '加一片' if more else '只翻面' if lost else '接到',
              20, rust if lost else dark, 650, 'middle')
    rect(43, 535, 1034, 95, '#123845', 12)
    label(68, 574, '第 5、6 拍，冲头还没回来。两次落空只翻面，带长维持三片。', 24, 'white', 650)
    label(68, 610, '第 7 拍，队首开始的左、右、左恰好对应接下来的雨。从这里起再也没有落空。', 20, '#c5eadf')
    shapes.append('</g></svg>')
    return '\n'.join(shapes)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    Path('belt.svg').write_bytes(diagram().encode('utf-8'))
