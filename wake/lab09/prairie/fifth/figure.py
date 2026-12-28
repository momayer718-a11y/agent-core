"""A static diagram from the exact coordinate trajectories of 16 and 447."""
from replay import direct
import json


def panels(stock):
    p, q = (set(map(tuple, stock[i])) for i in (16, 447))
    s = direct(p | q)
    a, b = direct(p), direct(q)
    c = s - a - b
    assert a | b | c == s and c == {(-2, j) for j in (-1, 0, 1)}
    rows = []
    for first in (s, a | b):
        states = [p | q, first]
        for _ in range(11):
            states.append(direct(states[-1]))
        rows.append(states)
    assert rows[0][4] == rows[0][12] == {(0, j) for j in (-1, 0, 1)}
    assert len(rows[1][12]) == 21
    return rows, (p, q), (a, b, c)


def render(stock):
    rows, init, groups = panels(stock)
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="654" viewBox="0 0 1120 654">',
           '<title>16 和 447 合放，第一拍保留或删除三格的两种结果</title>',
           '<rect width="1120" height="654" fill="#f6f7f4"/>',
           '<g font-family="sans-serif" fill="#173447">']

    def text(x, y, s, size=17, weight=400, anchor='start', fill='#173447'):
        doc.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{s}</text>')

    def rect(x, y, w, h, color, r=2):
        doc.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    text(32, 46, '同一起点，第一拍只差三格', 28, 700)
    colors = ['#1763a3', '#008475', '#d45023']
    for i, (x, name) in enumerate([(530, 'P 及单放同位格'), (714, 'Q 及单放同位格'), (900, '合放独有的 C')]):
        rect(x, 31, 14, 14, colors[i])
        text(x+22, 44, name, 16)
    for j, t in enumerate((0, 1, 2, 4, 12)):
        x = 146+194*j
        text(x+84, 99, f'第 {t} 拍', 19, 600, 'middle')
        for k in (0, 1):
            y = 116+244*k
            if j == 0:
                text(76, y+90, ('保留 C', '删去 C')[k], 21, 700, 'middle')
                text(76, y+118, ('原演化', '仅第一拍')[k], 16, 400, 'middle')
            rect(x, y, 168, 192, '#ffffff', 9)
            pts = rows[k][t]
            for i in range(-10, 5):
                for l in range(-6, 7):
                    u, v = x+84+12*l, y+130+12*i
                    if (i, l) not in pts:
                        rect(u-1, v-1, 2, 2, '#d0dbdf', 1)
                        continue
                    color = '#173447'
                    if t <= 1:
                        palette = groups if t else init
                        color = colors[next(m for m, g in enumerate(palette) if (i, l) in g)]
                    rect(u-5, v-5, 10, 10, color)
            assert all(-10 <= i <= 4 and -6 <= l <= 6 for i, l in pts)
            text(x+84, y+217, f'{len(pts)} 格', 16, 600, 'middle')
    text(32, 628, '第 2 拍起不再干预。各图位置和比例固定，显示全部活格。颜色只用于比较位置。', 17)
    return '\n'.join(doc+['</g>', '</svg>', ''])


if __name__ == '__main__':
    with open('aligned.json') as f:
        svg = render(json.load(f)['pool'])
    with open('example.svg', 'x') as f:
        f.write(svg)
