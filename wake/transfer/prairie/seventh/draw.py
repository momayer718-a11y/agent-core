"""Render the registered example and the launch table as static vector figures."""
from pathlib import Path
from fractions import Fraction as F
from math import log
from xml.sax.saxutils import escape
import csv

from audit import unconstrained
from ledger import experiment, reference
from events import ETA
from reconcile import j, Q

HERE = Path(__file__).resolve().parent
INK = '#142d3f'
SLATE = '#496275'
BLUE = '#395f99'
LIVE = '#00796c'
AMBER = '#bd521a'
LIGHT = '#d7e0e3'
BG = '#fbfcfa'


class Plot:
    def __init__(self, title, description, height):
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{height}" viewBox="0 0 1120 {height}">',
            f'<title>{escape(title)}</title><desc>{escape(description)}</desc>',
            '<g font-family="Arial, PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">',
        ]
        self.box(0, 0, 1120, height, BG)
        self.text(46, 53, title, 30, INK, 'start', 700)
        self.text(46, 88, description, 19, SLATE)

    def text(self, x, y, msg, size=17, color=INK, anchor='start', weight=400):
        self.svg.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" text-anchor="{anchor}" '
                        f'font-size="{size}" font-weight="{weight}">{escape(str(msg))}</text>')

    def box(self, x, y, w, h, color):
        self.svg.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}"/>')

    def line(self, a, b, c, d, color=LIGHT, w=1, dash=''):
        attr = f' stroke-dasharray="{dash}"' if dash else ''
        self.svg.append(f'<line x1="{a:.2f}" y1="{b:.2f}" x2="{c:.2f}" y2="{d:.2f}" '
                        f'stroke="{color}" stroke-width="{w}"{attr}/>')

    def path(self, pts, color, width=4, dash=''):
        path = ' '.join(f'{x:.2f},{y:.2f}' for x, y in pts)
        attr = f' stroke-dasharray="{dash}"' if dash else ''
        self.svg.append(f'<path d="M {path}" stroke="{color}" stroke-width="{width}" '
                        f'stroke-linejoin="round" stroke-linecap="round" fill="none"{attr}/>')

    def dot(self, x, y, color, radius=5):
        self.svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" '
                        f'fill="{color}" stroke="{BG}" stroke-width="1.5"/>')

    def finish(self):
        return '\n'.join([*self.svg, '</g></svg>', ''])


def table(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8', newline='') as src:
        return list(csv.DictReader(src))


def gap_chart():
    p = Plot('B 落后时推力更大，接缝提前合上',
             '过路件早已离开。时刻 39 的场脉冲刚过，试验台把 C、D 推开。', 616)
    info = table('events')[0]
    w = float(info['at_shock_p'])
    cones = {}
    closes = {}
    for name in ('live', 'replay'):
        track = []
        out = list(experiment(name, list(reference(24)), track))
        cones[name] = [r[1]*ETA/3 for r in track]
        closes[name] = out[-1][2]

    def gap(t, name):
        r = Q**t
        dist = (w+0.15)*j(18, r)-(w-0.075)*j(15, r)
        if name is not None:
            for n in (1, 2):
                if t > n:
                    dist -= 1.5*cones[name][n]*j(15, Q**(t-n))
        return max(0., dist)

    x = lambda t: 91+200*t
    y = lambda g: 470-680*g
    p.text(46, 143, 'CD 缝宽', 21, weight=700)
    for i, (name, color) in enumerate([('原场', LIVE), ('回放', AMBER), ('停场', SLATE)]):
        p.line(360+112*i, 136, 391+112*i, 136, color, 4, '7 5' if i == 2 else '')
        p.text(401+112*i, 143, name, 18, color, weight=600)
    for i in range(5):
        z = i/10
        p.line(x(0), y(z), x(3), y(z), LIGHT if i else SLATE, 1.3)
        p.text(x(0)-14, y(z)+6, f'{z:.1f}', 17, SLATE, 'end')
    for t in range(4):
        p.line(x(t), 186, x(t), 470, LIGHT, 1.3, '4 5')
        p.text(x(t), 498, t, 17, SLATE, 'middle')
    p.path([(x(i/80), y(gap(i/80, None))) for i in range(80, 241)], SLATE, 3, '7 6')
    p.text(x(3), y(gap(3, None))-14, '停场后再也追不上', 17, SLATE, 'end', 600)
    for name, color in (('replay', AMBER), ('live', LIVE)):
        t = closes[name]
        p.path([(x(i/80), y(gap(i/80, name))) for i in range(80, int(80*t)+1)]+[(x(t), y(0))], color)
        p.dot(x(t), y(0), color, 6)
    p.path([(x(i/80), y(gap(i/80, None))) for i in range(81)], INK)
    p.dot(x(1), y(gap(1, None)), INK, 6)
    p.text(x(1)-12, y(gap(1, None))-16, '有场峰值 0.20456', 17, INK, 'end', 600)
    p.line(x(closes['live']), 463, 385, 438, LIVE, 1.5)
    p.text(378, 441, '原场 1.814', 18, LIVE, 'end', 700)
    p.line(x(closes['replay']), 458, 545, 424, AMBER, 1.5)
    p.text(551, 422, '回放 2.116', 18, AMBER, weight=700)
    p.text(391, 532, '破坏后经过的周期数', 18, SLATE, 'middle')
    p.line(737, 123, 737, 537)
    p.text(772, 143, '随后三次脉冲的强度 f', 21, weight=700)
    for i in range(4):
        h = 470-94*i
        p.line(799, h, 1080, h, LIGHT if i else SLATE)
        p.text(790, h+6, f'{i/10:.1f}', 15, SLATE, 'end')
    for k in (1, 2, 3):
        center = 848+93*(k-1)
        for idx, (name, color) in enumerate([('live', LIVE), ('replay', AMBER)]):
            f = cones[name][k]
            xx = center+(-19 if not idx else 19)
            p.box(xx-15, 470-940*f, 30, 940*f, color)
            p.text(xx, 460-940*f, f'{f:.2f}', 15, color, 'middle', 600)
        p.text(center, 498, 39+k, 17, SLATE, 'middle')
    p.text(938, 532, '场脉冲时刻', 18, SLATE, 'middle')
    p.line(46, 556, 1074, 556)
    p.text(46, 589, 's = 0.41842，g = 3，d = 0.15。回放沿用未破坏时的脉冲。原场提前约 0.302 周期闭合。', 18)
    return p.finish()


def start_chart():
    p = Plot('格点漏掉了能启动的窄区间',
             '左图每格是一组初值。横线下的 384 组（s ≤ 1）全部失败。右图取两个格点之间的启动量。', 636)
    x0, y0 = 90, 174
    size = 11
    p.text(46, 138, '启动量 s', 20, weight=700)
    colors = {'pass': LIVE, 'miss': '#bccad3', 'split': '#e7b394'}
    for idx, (name, key) in enumerate([('通过 221', 'pass'), ('断开 1190', 'split'), ('未追上 125', 'miss')]):
        xx = 195+147*idx
        p.box(xx, 121, 17, 17, colors[key])
        p.text(xx+25, 136, name, 17)
    rows = table('launch')
    for row in rows:
        i, k = int(row['s8']), int(row['g16'])
        p.box(x0+(k-1)*size, y0+(32-i)*size, size-0.75, size-0.75, colors[row['result']])
    for i in (4, 8, 12, 16, 20, 24, 28, 32):
        p.text(x0-12, y0+(32-i)*size+11, f'{i/8:.1f}', 16, SLATE, 'end')
    for k in range(8, 49, 8):
        p.text(x0+(k-0.5)*size, 551, f'{k/16:.1f}', 16, SLATE, 'middle')
    p.line(x0-3, y0+24*size-0.4, 625, y0+24*size-0.4, INK, 2)
    p.text(354, 580, '初始间距 g', 18, SLATE, 'middle')
    p.line(656, 120, 656, 582)
    p.text(692, 138, 'B 的位置', 20, weight=700)
    p.text(1075, 138, 's = 0.41842，g = 3', 17, SLATE, 'end')
    xx = lambda t: 724+t*49
    yy = lambda m: 465-75*m
    for i in range(5):
        p.line(xx(0), yy(i), xx(7), yy(i), LIGHT if i else SLATE)
        p.text(708, yy(i)+6, i, 17, SLATE, 'end')
    for i in range(8):
        p.text(xx(i), 551, i, 16, SLATE, 'middle')
        p.line(xx(i), yy(0), xx(i), yy(0)+5, SLATE)
    track = []
    start = F('.41842')
    for n in range(1, 8):
        x, s = map(float, unconstrained(start, n))
        if n == 7:
            tc = log(1-(3-x)/(10*s))/log(.9)
            impact = 6+tc
            speed = .95*s*.9**tc/3
        for i in range(40):
            t = i/40
            if n == 7 and t >= tc:
                continue
            track.append((xx(n-1+t), yy(x+10*s*(1-.9**t))))
    p.line(xx(0), yy(3), xx(impact), yy(3), AMBER, 2.5, '6 5')
    p.text(734, 222, 'C、D 起初停在位置 3', 17, AMBER)
    p.path([*track, (xx(impact), yy(3))], BLUE)
    joint = [(xx(impact+(1-tc)*i/40), yy(3+speed*j(16, Q**((1-tc)*i/40)))) for i in range(41)]
    p.path(joint, LIVE, 5)
    for n in range(7):
        x, _ = unconstrained(start, n+1)
        p.dot(xx(n), yy(float(x)), BLUE)
    p.dot(xx(impact), yy(3), LIVE, 6)
    p.text(953, 292, '首次相撞', 17, LIVE, 'end', 700)
    p.text(953, 316, '约 6.133', 16, LIVE, 'end')
    p.line(962, 285, xx(impact)-8, yy(3)+7, LIVE)
    p.text(895, 580, '启动后经过的周期数', 18, SLATE, 'middle')
    p.text(46, 614, '蓝点为脉冲时刻。B 一度向左运动，转向后赶上 C、D。绿色曲线表示三件已经同速。', 17)
    return p.finish()


def figures():
    return {'gap.svg': gap_chart(), 'launch.svg': start_chart()}


if __name__ == '__main__':
    for name, contents in figures().items():
        (HERE/name).write_text(contents, encoding='utf-8')
