"""Static diagrams. Labels and plotted values are derived from exact route data."""
import csv
from fractions import Fraction as R
from math import hypot
from pathlib import Path
from xml.sax.saxutils import escape
from lifetime import life

ROOT = Path(__file__).resolve().parent
NAVY, TEAL, RUST = '#123950', '#00786F', '#B1461F'
SLATE, MUTED, RULE, PAPER = '#526C79', '#708794', '#CDD9D8', '#FAFBF8'


def rows(filename):
    return list(csv.DictReader((ROOT/filename).read_text().splitlines(), delimiter='\t'))


def num(x):
    return f'{x:.2f}'.rstrip('0').rstrip('.')


class Page:
    def __init__(self, w, h, title):
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">',
            '<title>'+escape(title)+'</title>',
            f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',
            '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
        ]

    def text(self, x, y, s, size=21, c=NAVY, weight=500, align='middle'):
        self.items.append(f'<text x="{num(x)}" y="{num(y)}" text-anchor="{align}" '
                          f'font-size="{size}" font-weight="{weight}" fill="{c}">{escape(s)}</text>')

    def line(self, pts, c, width=2, dash=''):
        pairs = ' '.join(f'{num(x)},{num(y)}' for x, y in pts)
        more = f' stroke-dasharray="{dash}"' if dash else ''
        self.items.append(f'<polyline points="{pairs}" fill="none" stroke="{c}" '
                          f'stroke-linecap="round" stroke-linejoin="round" stroke-width="{width}"{more}/>')

    def dot(self, x, y, r, fill, stroke='none', width=1):
        self.items.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{r}" '
                          f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')

    def arrow(self, start, end, c, width=4, where=.55):
        a, b = start
        x, y = end
        length = hypot(x-a, y-b)
        dx, dy = (x-a)/length, (y-b)/length
        u, v = a+(x-a)*where, b+(y-b)*where
        self.line([start, end], c, width)
        tri = [(u+10*dx, v+10*dy), (u-8*dx+9*dy, v-8*dy-9*dx),
               (u-8*dx-9*dy, v-8*dy+9*dx)]
        coords = ' '.join(f'{num(i)},{num(j)}' for i, j in tri)
        self.items.append(f'<polygon points="{coords}" fill="{c}"/>')

    def label(self, point, name, c=NAVY):
        x, y = point
        self.dot(x, y, 21, PAPER, c, 2.5)
        self.text(x, y+7, str(name), 21, c, 650)

    def finish(self):
        return '\n'.join(self.items+['</g>', '</svg>', ''])


def split():
    data = next(row for row in rows('fresh740000.tsv') if row['id'] == '740288')
    pg = Page(1100, 450, '两条水路分流。经 9 的水从一半升到三分之二。')
    pg.line([(550, 26), (550, 424)], RULE)
    for offset, col, name in ((0, 'B', '没有拉线'), (550, 'A', '拉线一次')):
        f = R(data['f'+col].split(',')[0])
        risk = float(R(data['risk'+col]))*100
        pg.text(offset+34, 46, col+'   '+name, 26, NAVY, 650, 'start')
        pg.text(offset+514, 45, '经 9 的支路', 20, TEAL, 550, 'end')
        loc = {i: (offset+x, y) for i, x, y in [
            (4, 52, 197), (8, 145, 197), (9, 275, 97),
            (12, 275, 297), (13, 405, 197), (14, 498, 197)]}
        for seq, rate, c in [((4, 8), 1, SLATE), ((13, 14), 1, SLATE),
                             ((8, 9, 13), f, TEAL), ((8, 12, 13), 1-f, MUTED)]:
            for i, j in zip(seq, seq[1:]):
                pg.arrow(loc[i], loc[j], c, int(12*rate))
        for key, point in loc.items():
            pg.label(point, key, TEAL if key in (8, 9, 13) else SLATE)
        pg.text(offset+275, 172, str(f), 28, TEAL, 700)
        pg.text(offset+275, 241, str(1-f), 25, SLATE, 600)
        pg.line([(offset+33, 339), (offset+517, 339)], RULE)
        m = life(tuple(map(R, data['p'+col].split(','))))[0]
        mean = float(m+(3 if col == 'B' else 2))
        pg.text(offset+275, 378, f'平均首断时间    {mean:.3f} 轮', 22, NAVY, 600)
        pg.text(offset+275, 419, f'第 3 轮末原路已断    {risk:.2f}%', 22, RUST, 600)
    return pg.finish()


def boundary():
    points = {}
    for r in rows('parallel.tsv'):
        a, b = map(int, r['id'].split(','))
        k = 2*a+b
        p, q = (list(map(R, r[key].split(','))) for key in ('pB', 'pA'))
        values = (48*(q[0]-p[0])-1, 48*(q[1]-p[1])-1, R(r['exactDL']))
        assert points.setdefault(k, values) == values
    assert set(points) == set(range(25))
    pg = Page(1100, 464, '两段并联对照。旁路权重为 7 时每段平均延寿，整条路却更早断。')
    pg.text(35, 41, '平均余寿变化（轮）', 22, NAVY, 600, 'start')
    colors = [MUTED, TEAL, RUST]
    titles = ['第一段', '第二段', '整条路']
    for i, (c, label) in enumerate(zip(colors, titles)):
        x = 393+138*i
        pg.line([(x, 34), (x+31, 34)], c, 3, '6 5' if i == 0 else '')
        pg.dot(x+15, 34, 4.5, c)
        pg.text(x+41, 40, label, 18, NAVY, 500, 'start')

    def coord(k, v):
        return 76+30*k, 228-float(v)*151

    for i in range(-2, 3):
        a, y = coord(0, i/2)
        pg.line([(a, y), coord(24, i/2)], RULE if i else NAVY, 1 if i else 1.8)
        pg.text(a-13, y+6, f'{i/2:g}'.replace('-', '−'), 16, SLATE, 400, 'end')
    for k in range(25):
        x, y = coord(k, -1)
        if k % 2 == 0 or k == 7:
            pg.text(x, y+26, str(k), 16, RUST if k == 7 else NAVY, 650 if k == 7 else 450)
    pg.line([coord(7, -1), coord(7, 1)], RUST, 1.4, '4 5')
    for i, color in enumerate(colors):
        seq = [coord(k, points[k][i]) for k in range(25)]
        pg.line(seq, color, 3.4 if i == 2 else 2.4, '6 5' if i == 0 else '')
        for k, (x, y) in enumerate(seq):
            pg.dot(x, y, 4.6 if k == 7 else 3.35, color, PAPER, 1)
    pg.text(436, 441, '旁路权重  k = 2a + b', 19)
    pg.line([(827, 73), (827, 383)], RULE)
    pg.text(860, 117, 'k = 7', 28, NAVY, 650, 'start')
    for i, col in enumerate(colors):
        y = 185+66*i
        pg.text(856, y, titles[i], 20, NAVY, 500, 'start')
        val = f'{float(points[7][i]):+.4f}'.replace('-', '−')
        pg.text(1065, y, val, 22, col if i else SLATE, 650, 'end')
    return pg.finish()


def detour():
    pg = Page(1080, 390, '两束等阻长管。只刮 u 到 v，横管 w 到 a 反向。')
    loc = dict(s=(74, 192), w=(315, 76), a=(315, 307),
               u=(665, 76), v=(665, 307), t=(922, 307))
    for i, j in ['sw', 'au', 'av', 'vt']:
        pg.arrow(loc[i], loc[j], SLATE, 4)
    for i, j in ['sa', 'wu']:
        pg.arrow(loc[i], loc[j], MUTED, 9)
    pg.arrow(loc['u'], loc['v'], TEAL, 10)
    pg.arrow((302, 80), (302, 302), RUST, 3, .47)
    pg.arrow((328, 302), (328, 80), RUST, 3, .47)
    pg.text(263, 195, 'B', 22, RUST, 700)
    pg.text(366, 201, 'A', 22, RUST, 700)
    for i, point in loc.items():
        pg.label(point, i, TEAL if i in 'uv' else NAVY)
    pg.text(167, 106, '8 段', 19, SLATE)
    pg.text(156, 289, '长管束', 19, SLATE)
    pg.text(494, 46, '长管束', 19, SLATE)
    pg.text(490, 345, '2 段', 19, SLATE)
    pg.text(737, 101, '只刮 u–v', 24, TEAL, 650, 'start')
    pg.text(737, 156, 'B    88 / 161', 21, NAVY, 550, 'start')
    pg.text(737, 197, 'A    176 / 279', 21, NAVY, 550, 'start')
    return pg.finish()


def generate():
    return {'split.svg': split(), 'boundary.svg': boundary(), 'detour.svg': detour()}


if __name__ == '__main__':
    print(generate()['split.svg'], end='')
