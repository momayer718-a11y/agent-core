"""Render four of the registered contact runs. No files are written."""
from pathlib import Path
from html import escape
import json
import sys

CASES = [
    ('000101', '000000', '六站 · 无机关', '间隔 2、4 交替', '每站 6 拍做 2 件'),
    ('000101', '000001', '六站 · 只装在 5', '只触发一次', '此后每站 3 拍做 1 件'),
    ('00011', '00001', '五站 · 只装在 4', '持续局部等待', '每站 3 拍做 1 件'),
    ('00011', '11111', '五站 · 全装', '等待位置不断移动', '每站 10 拍做 3 件'),
]
N = 18


def run(s, a, length=N):
    n = len(s)
    earlier = set()
    rows = []
    for _ in range(length):
        out = list(s)
        now = set()
        marks = []
        for i in range(n):
            if s[i-1]+s[i] != '10':
                marks.append('.')
            elif a[i] == '1' and {(i-1) % n, (i+1) % n} <= earlier:
                marks.append('w')
            else:
                marks.append('X')
                out[i-1], out[i] = '0', '1'
                now.add(i)
        s = ''.join(out)
        earlier = now
        rows.append(''.join(marks))
    return [''.join(column) for column in zip(*rows)]


def cases():
    src = Path(__file__).with_name('contact.jsonl')
    data = {r['active']: r for r in map(json.loads, src.read_text().splitlines())}
    for s, a, desc, line, summary in CASES:
        row = data[a]
        lag, p, jobs, lo, hi, held, peak, idle = row['records'][row['by_start'][int(s, 2)-1]]
        v = run(s, a)
        block = [r[lag:lag+p] for r in v]
        if any(r.count('X') != jobs for r in block) or sum(r.count('w') for r in block) != held:
            raise ValueError(a)
        yield s, a, desc, line, summary, v, lag


def diagram():
    width, height = 1200, 1008
    ink, teal, faint, pale = '#142e3b', '#036e72', '#455f6f', '#c6d5da'
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
              f'viewBox="0 0 {width} {height}" role="img">',
              '<title>工位逐拍开工与同时交回触发的等待</title>']
    def rect(x, y, w, h, fill, radius=0):
        pieces.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                      f'rx="{radius}" fill="{fill}"/>')
    def label(x, y, value, size=20, color=ink, weight=400, center=False):
        anchor = 'middle' if center else 'start'
        pieces.append(f'<text x="{x}" y="{y}" font-family="sans-serif" font-size="{size}" '
                      f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}">'
                      f'{escape(str(value))}</text>')
    def point(x, y, mark):
        if mark == 'w':
            pieces.append(f'<path d="M{x} {y-11} l11 11 -11 11 -11 -11 Z" fill="#a24714"/>')
        elif mark == 'X':
            rect(x-10, y-8, 20, 16, teal, 4)
        else:
            pieces.append(f'<circle cx="{x}" cy="{y}" r="2.8" fill="{pale}"/>')
    rect(0, 0, width, height, '#f5f8f9')
    label(40, 57, '两把手同时交回时，等一拍', 34, weight=700)
    for x, symbol, text in [(690, 'X', '开工'), (813, 'w', '触发等待'), (998, '.', '其余时间')]:
        point(x, 46, symbol)
        label(x+23, 53, text)
    label(40, 100, '每行是一个工位，按从左到右的顺序读。浅蓝底从整圈开始循环的那一拍起。', 21, faint)
    label(45, 150, '初始把手与机关位置', 18, faint)
    label(315, 150, '工位', 18, faint, center=True)
    for t in range(N):
        label(379+44*t, 150, t, 18, faint, center=True)
    for j, (s, a, desc, line, summary, v, lag) in enumerate(cases()):
        y = 166+j*201
        rect(24, y, 1152, 188, '#ffffff', 13)
        rect(357+44*lag, y+9, (N-lag)*44, 170, '#e6f3f5', 6)
        label(45, y+41, desc, 24, ink, 700)
        label(45, y+73, s, 20, faint)
        label(45, y+119, line, 21, ink)
        label(45, y+151, summary, 20, teal, 600)
        for i, marks in enumerate(v):
            cy = y+94+(2*i-len(v)+1)*14
            label(315, cy+6, i, 17, faint, center=True)
            if a[i] == '1':
                rect(285, cy-8, 4, 16, '#a24714', 2)
            for t, mark in enumerate(marks):
                point(379+44*t, cy, mark)
    label(40, 992, '橙色短线标出装有机关的工位。顶端数字为验收用的拍号，工位读不到它。', 17, faint)
    pieces.append('</svg>')
    return '\n'.join(pieces)+'\n'


if __name__ == '__main__':
    if sys.argv[1:] == ['--svg']:
        print(diagram(), end='')
    else:
        print('X 开工    w 同时交回触发等待    . 其余时间')
        for s, a, desc, line, summary, v, lag in cases():
            print(desc, s, line, summary, '循环起点', lag)
            for i, row in enumerate(v):
                print(i, row)
