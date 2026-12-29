"""Static, self-contained diagrams from the registered paths and exact bounds."""
from csv import DictReader
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from io import StringIO

from sand import Sand, bits


INK = '#17334a'
SLATE = '#486070'
BLUE = '#275da0'
TEAL = '#007566'
RED = '#a94725'
DIM = '#97acb4'


def text(x, y, word, size=20, color=INK, weight=400, anchor='start'):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{color}" font-weight="{weight}">{word}</text>')


def start(title, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="{height}" '
        f'viewBox="0 0 1140 {height}" role="img">',
        f'<title>{title}</title>',
        f'<rect width="1140" height="{height}" fill="#f5f8f9"/>',
        '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
        text(36, 49, title, 29, INK, 650)
    ]


def stop(items):
    return '\n'.join([*items, '</g>', '</svg>', ''])


def line(x, y, u, v, color, width):
    return (f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round"/>')


def point(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def detour():
    drawing = start('四张单都不去 0 和 1，为什么两端重新接通了？', 590)
    drawing.append(text(36, 91, '过去依次走 02、03、14、15。未来固定为 23、45、24、35。图中只画接手者回来前仍有脚印的路。', 21, SLATE))
    s = Sand(6)
    old = s.history(tuple(s.bit[e] for e in ((0, 2), (0, 3), (1, 4), (1, 5))))
    new = tuple(s.bit[e] for e in ((2, 3), (4, 5), (2, 4), (3, 5)))
    panels = [
        ('准时到场', BLUE, old, True, '24 沿 2—0—1—4 走', '遮住 01 就断开'),
        ('失约，保留旧印', TEAL, old, False, '24 新开 2—4', '替路 0—2—4—1 接通'),
        ('失约，抹去旧印', RED, (0,)*4, False, '23、45 各自穿沙', '0 和 1 都无人经过')
    ]
    for i, (title, color, state, on, caption, result) in enumerate(panels):
        log = s.replay(state, new, on)
        graph = log[-1][2]
        assert s.linked(graph & ~1) == (i == 1)
        path = s.route(graph, 1) if s.linked(graph) else 0
        center = 202+368*i
        drawing.append(f'<rect x="{center-170}" y="119" rx="15" width="340" height="401" fill="white"/>')
        drawing.append(text(center, 165, title, 24, color, 650, 'middle'))
        xy = [(center-62, 303), (center+62, 303), (center-113, 217),
              (center-113, 389), (center+113, 217), (center+113, 389)]
        for b in bits(graph):
            u, v = s.edge[b]
            drawing.append(line(*xy[u], *xy[v], color if b & path else DIM, 8 if b & path else 5))
        for z, (x, y) in enumerate(xy):
            drawing.append(point(x, y, 21, color if z < 2 else INK))
            drawing.append(text(x, y+7, z, 21, 'white', 650, 'middle'))
        drawing.append(text(center, 453, caption, 20, SLATE, 400, 'middle'))
        drawing.append(text(center, 492, result, 22, color, 650, 'middle'))
    drawing.append(text(36, 562, '关键在前两单。23 经过 0，45 经过 1，旧脚印到期前又被踩了一遍。', 22, INK, 550))
    return stop(drawing)


def intervals(bounds, scores):
    rows = list(DictReader(StringIO(bounds)))
    laws = {row['law']: Q(row['event_weight'])/int(row['words']) for row in rows}
    other = {(row['symmetry'], row['goal']): Q(row['event_weight'])/int(row['words'])
             for row in DictReader(StringIO(scores))}
    scale = 10**6

    def x(v):
        return 251+round(v*scale*41)

    def number(v):
        with localcontext() as ctx:
            ctx.prec = 24
            return format(Decimal(v.numerator)*scale/Decimal(v.denominator), '.4f')

    drawing = start('任意七单都独立均匀，第八单仍能改变转机出现的概率', 439)
    drawing.append(text(36, 91, '六点，前后各四单。横轴为每百万次中两端都没被点名却严格恢复的理论次数。', 21, SLATE))
    for tick in range(0, 16, 3):
        pos = 251+41*tick
        drawing.append(line(pos, 153, pos, 366, '#d3dfe3', 2))
        drawing.append(text(pos, 391, tick, 18, SLATE, 450, 'middle'))
    mid = x(laws['iid'])
    drawing.append(f'<path d="M{mid} 149 V368" stroke="{INK}" stroke-dasharray="5 6" stroke-width="2"/>')
    drawing.append(text(mid, 135, '八单独立   '+number(laws['iid']), 19, INK, 600, 'middle'))
    drawing.append(text(1110, 135, '可达范围', 19, SLATE, 600, 'end'))
    for i, (title, color, lo, hi) in enumerate([
        ('可利用地点关系', RED, laws['low'], laws['high']),
        ('只认重复的位置', BLUE, other['labels', 'min'], other['labels', 'max']),
        ('只认重复的次数', TEAL, other['positions', 'min'], other['positions', 'max'])
    ]):
        y = 188+75*i
        drawing.append(text(36, y+8, title, 22, color, 600))
        drawing.append(line(x(lo), y, x(hi), y, color, 9))
        drawing.append(point(x(lo), y, 7, color))
        drawing.append(point(x(hi), y, 7, color))
        drawing.append(text(1110, y+7, number(lo)+' – '+number(hi), 19, INK, 550, 'end'))
    drawing.append(text(36, 421, '区间两端都有来单分布能够达到。它们表达模型的可能范围，不表示抽样误差。', 18, SLATE))
    return stop(drawing)


def figures(bounds, scores):
    return {'detour.svg': detour(), 'intervals.svg': intervals(bounds, scores)}
