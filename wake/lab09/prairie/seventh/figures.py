"""Draw static evidence figures from the tables. No system fonts are embedded."""
import json
from html import escape
from math import cos, pi, sin
from pathlib import Path
import sys
from turn import program, word

PAPER, DARK, GREY = '#faf9f5', '#152f40', '#435e6a'
RULE, TEAL, CORAL = '#c5d0cd', '#006963', '#a73f22'
LIGHT, BLUSH, WHITE = '#d8eee8', '#f9e5d9', '#ffffff'


class Svg:
    def __init__(self, title, height, desc):
        self.v = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{height}" '
                  f'viewBox="0 0 1120 {height}" role="img">',
                  '<title>'+escape(title)+'</title>', '<desc>'+escape(desc)+'</desc>']
        self.rect(0, 0, 1120, height, PAPER, 0)

    def text(self, x, y, s, size=22, col=DARK, anchor='middle', bold=False, mono=False):
        f = 'Menlo, Consolas, monospace' if mono else 'Arial, PingFang SC, Noto Sans CJK SC, sans-serif'
        self.v.append(f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" fill="{col}" '
                      f'font-family="{f}" font-weight="{700 if bold else 400}" '
                      f'font-size="{size}">{escape(str(s))}</text>')

    def rect(self, x, y, w, h, fill, r=8):
        self.v.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def line(self, x, y, a, b, col=RULE, width=2):
        self.v.append(f'<line x1="{x:g}" y1="{y:g}" x2="{a:g}" y2="{b:g}" '
                      f'stroke="{col}" stroke-width="{width}" stroke-linecap="round"/>')

    def dot(self, x, y, r, fill, stroke=DARK, w=2):
        self.v.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{w}"/>')

    def arrow(self, x, end, y):
        self.line(x, y, end, y, GREY, 2)
        for d in (-1, 1):
            self.line(end-7, y+d*5, end, y, GREY, 2)

    def finish(self):
        return '\n'.join(self.v+['</svg>', ''])


def braid(d, x, y, p, hot=None):
    for i, j in enumerate(p):
        a, b = x+(i-1)*49, x+(j-1)*49
        d.line(a, y, b, y+86, WHITE, 11)
        d.line(a, y, b, y+86, CORAL if hot == (i, j) else GREY, 5)
    for j in range(3):
        a = x+(j-1)*49
        d.dot(a, y, 14, DARK)
        d.text(a, y+6, j, 17, WHITE, bold=True)
        d.dot(a, y+86, 14, WHITE)
        d.text(a, y+92, j, 17, DARK, bold=True)


def parity_fig(data):
    d = Svg('同一批接触，先后顺序写回奇偶', 584,
            '每处前段结束时本地按编号一一对应。之后先碰黑零白一，最后两次的次序由前段记录决定。')
    d.text(36, 45, '只改最后两次的先后', 29, DARK, 'start', True)
    d.text(1084, 44, '上排为黑头，下排为白头。橙线标出刚碰的两头。', 19, GREY, 'end')
    d.line(36, 67, 1084, 67)
    expected = {tuple(b): tuple(z) for b, z in data['outputs']}
    xs = [255, 485, 715, 945]
    for bit, y in enumerate((148, 394)):
        color = CORAL if bit else TEAL
        d.rect(32, y-13, 120, 116, BLUSH if bit else LIGHT, 10)
        d.text(92, y+15, '前段换搭档', 19, color)
        d.text(92, y+57, '奇数次' if bit else '偶数次', 27, color, bold=True)
        d.text(92, y+87, '记录 '+str(bit), 18, color)
        p = (0, 1, 2)
        suffix = program(0, bit)[-3:]
        for j, x in enumerate(xs):
            edge = None if not j else suffix[j-1]
            if edge is not None:
                was = p[edge[0]] == edge[1]
                p = word(p, [edge])
                d.arrow(xs[j-1]+85, x-85, y+43)
                tag = f'黑 {edge[0]}  碰白 {edge[1]}'
                flag = '已相接' if was else '换搭档'
            else:
                tag, flag = '前段结束', '都回到 012'
            d.text(x, y-38, tag, 21, DARK, bold=True)
            braid(d, x, y, p, edge)
            if j != 3:
                d.text(x, y+143, flag, 20, GREY)
            else:
                assert p == expected[bit, 0][:3]
                answer = ''.join(map(str, p))+'   '+('奇' if bit else '偶')
                d.rect(x-78, y+115, 156, 42, color, 8)
                d.text(x, y+144, answer, 23, WHITE, bold=True)
    d.line(36, 320, 1084, 320)
    return d.finish()


def ring(d, x, y, m, start=False):
    angles = [2*pi*(i-1.5)/8 for i in range(8)]
    pos = [(x+70*cos(a), y+70*sin(a)) for a in angles]
    d.dot(x, y, 70, 'none', RULE)
    for a, b in m:
        if start:
            color = CORAL if a in (1, 2) else GREY
        else:
            color = CORAL if min(b-a, 8+a-b) == 2 else TEAL
        d.line(*pos[a], *pos[b], PAPER, 11)
        d.line(*pos[a], *pos[b], color, 5)
    for i, (u, v) in enumerate(pos):
        d.dot(u, v, 6, DARK, PAPER, 1)
        if start:
            d.text(x+91*cos(angles[i]), y+91*sin(angles[i])+6, i, 17, GREY)


def two_fig(data):
    d = Svg('两边各占一半，合起来却能全对', 600,
            '两种起盘经过局部维修得到四种终盘。甲总有两根短距二的线，乙有零根或四根。')
    d.text(164, 47, '起盘', 25, DARK, bold=True)
    d.text(727, 46, '终盘两种，各占一半', 25, DARK, bold=True)
    d.line(38, 67, 1082, 67)
    d.line(344, 84, 344, 559)
    for i, ex in enumerate(data['examples']):
        y = 182+250*i
        d.text(42, y+9, '甲乙'[i], 26, DARK, bold=True)
        ring(d, 164, y, ex['start'], True)
        d.arrow(272, 395, y)
        for x, (m, n) in zip([557, 895], ex['joint'], strict=True):
            assert n == 2
            ring(d, x, y, m)
            length = sum(min(b-a, 8+a-b) == 2 for a, b in m)
            d.text(x, y+111, '跨一格的线有 '+str(length)+' 根', 22, CORAL, bold=True)
    d.line(38, 313, 1082, 313)
    d.text(164, 554, '只换两根线', 20, GREY)
    return d.finish()


def clock_fig(data):
    d = Svg('同一刻看，两盘一直相同', 450,
            '第一次提议使两张盘会合，乙比甲多一次动作。乙在第八次提议时采样，甲在第九次。')
    d.text(36, 46, '第一次提议过后，两张盘一直相同', 29, DARK, 'start', True)
    d.line(36, 70, 1084, 70)
    d.text(36, 117, '提议序号', 21, GREY, 'start')
    d.text(36, 194, '甲累计动作', 22, TEAL, 'start', True)
    d.text(36, 262, '乙累计动作', 22, CORAL, 'start', True)
    for i, (left, right) in enumerate(zip(*data['example']['records'], strict=True)):
        x = 220+102*i
        d.text(x, 117, i+1, 22, GREY)
        d.line(x, 135, x, 283, RULE, 1)
        assert left[4] == right[4]
        for j, row in enumerate((left, right)):
            y = 186+68*j
            color = CORAL if j else TEAL
            selected = row[3] == 8
            d.dot(x, y, 23, color if selected else PAPER, color if selected else RULE)
            d.text(x, y+8, row[3], 24, WHITE if selected else DARK, bold=True)
            if selected:
                off = 805 if j else 1019
                if j:
                    d.line(x, y+24, off, 328, color, 3)
                else:
                    d.line(x, y+24, x-35, y+45, color, 3)
                    d.line(x-35, y+45, x-35, 304, color, 3)
                    d.line(x-35, 304, off, 328, color, 3)
                d.rect(off-80, 328, 160, 58, BLUSH if j else LIGHT, 8)
                d.text(off, 365, ''.join(map(str, row[4])), 23, color, bold=True, mono=True)
                d.text(off, 419, ('乙' if j else '甲')+'的第八次', 20, color, bold=True)
    d.text(36, 348, '若都等第八次动作才看，就读到了相邻两刻。', 23, DARK, 'start', True)
    d.text(36, 396, '右侧数字是黑头 0 至 6 各自接到的白头编号。', 19, GREY, 'start')
    return d.finish()


def render(name):
    f = {'turn': parity_fig, 'two': two_fig, 'clockwork': clock_fig}[name]
    p = Path(__file__).with_name(name+'.json')
    return f(json.loads(p.read_text(encoding='utf-8')))


if __name__ == '__main__':
    print(render(sys.argv[1]), end='')
