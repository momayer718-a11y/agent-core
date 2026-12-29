"""Static drawing of the recorded five-column routes, unrolled at column zero."""
from pathlib import Path
from math import hypot


INK = '#173344'
FAINT = '#C2D0D8'
MUTED = '#506977'
GREEN = '#007762'
ORANGE = '#BF510A'
RED = '#BA3439'


def label(x, y, text, size=18, colour=INK, bold=False, align='start'):
    weight = 700 if bold else 400
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
          f'text-anchor="{align}" fill="{colour}">{text}</text>')


def line(x, y, xx, yy, colour=FAINT, width=3):
    print(f'<line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" '
          f'stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>')


def arrow(p, q, colour):
    x, y = p
    xx, yy = q
    length = hypot(xx-x, yy-y)
    u, v = (xx-x)/length, (yy-y)/length
    end_x, end_y = xx-22*u, yy-22*v
    line(x+19*u, y+19*v, end_x-8*u, end_y-8*v, colour, 5)
    a, b = end_x-13*u, end_y-13*v
    print(f'<path d="M{end_x} {end_y} L{a-7*v} {b+7*u} '
          f'L{a+7*v} {b-7*u} Z" fill="{colour}"/>')


def panel(y, route, title, note, colour):
    print(f'<rect x="20" y="{y}" width="1130" height="171" rx="12" fill="#FFFFFF"/>')
    label(46, y+42, title, 22, bold=True)
    label(46, y+90, str(len(route))+' 步', 32, colour, True)
    label(46, y+132, note, 17, MUTED)
    points = {(2*c+r): (323+151*j, y+43+84*r)
              for j, c in enumerate([0, 4, 3, 2, 1]) for r in (0, 1)}
    points[11] = 1078, y+127
    points[10] = 1078, y+43
    for dy in (43, 127):
        line(323, y+dy, 1078, y+dy)
    for j in range(1, 5):
        line(323+151*j, y+43, 323+151*j, y+127)
    current = 0
    visited = {0}
    jam = False
    for step in route:
        index = int(step[0])
        assert current % 10 == index
        if step.endswith('*'):
            assert step == '4V*'
            jam = True
            x, top = points[4]
            line(x, top+18, x, top+30, RED, 5)
            for k in (-1, 1):
                line(x-9, top+42-k*9, x+9, top+42+k*9, RED, 4)
            label(x-20, top+47, '断', 16, RED, True, 'end')
            continue
        if step == '1V':
            break
        target = index ^ 1 if step[1] == 'V' else (index + (-2 if step[1] == 'L' else 2)) % 10
        if index == 3 and target == 1:
            target = 11
        arrow(points[current], points[target], colour)
        current = target
        visited.add(target)
    assert current in (1, 11)
    for i, (x, cy) in points.items():
        active = i in visited
        border = colour if active else FAINT
        fill = colour if i == 3 and active else '#FFFFFF'
        print(f'<circle cx="{x}" cy="{cy}" r="18" fill="{fill}" stroke="{border}" stroke-width="3"/>')
        label(x, cy+6, i % 10, 18, '#FFFFFF' if fill == colour else (INK if active else MUTED), True, 'middle')
    label(292, y+49, '入', 16, colour, True, 'end')
    label(292 if current == 1 else 1109, y+133, '出', 16, colour, True,
          'end' if current == 1 else 'start')
    if jam:
        label(1002, y+88, '读 1，写 0' if colour == ORANGE else '读 0，写 0',
              17, colour, True, 'middle')


def main():
    lines = Path(__file__).with_name('mechanism.txt').read_text().splitlines()
    paths = {r[1]: r[2:] for r in map(str.split, lines) if r[0] == 'path'}
    print('<svg xmlns="http://www.w3.org/2000/svg" width="1170" height="724" viewBox="0 0 1170 724">')
    print('<title>同一条竖轨两次被封，第一次绕行写下第二次的选择</title>')
    print('<desc>平日八步。第一次碰壁后在三号右转，共十一步，第二次三号左转，共八步。</desc>')
    print('<rect width="1170" height="724" rx="18" fill="#EFF4F6"/>')
    print('<g font-family="sans-serif">')
    label(36, 49, '同一处碰壁，改变发生在 3 号', 30, bold=True)
    label(36, 84, '沿环轨展开。两端的 0 和 1 分别是同一入口和同一出口。箭头为本趟实际路线。', 18, MUTED)
    panel(111, paths['ordinary'], '日常行程', '不经过 3 号', '#275E8B')
    panel(295, paths['first'], '第一次封住 4 与 5', '3 号向右，绕远送达', ORANGE)
    panel(479, paths['next'], '再次封住 4 与 5', '3 号向左，直接到 1 号', GREEN)
    label(36, 694, '每次选路算一步，含红叉处碰壁和从 1 号出站。两次断路都持续到整趟结束。', 18, MUTED)
    print('</g>')
    print('</svg>')


if __name__ == '__main__':
    main()
