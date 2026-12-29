"""A registered interior point and its paired history. No interpolation of outcomes."""
from fractions import Fraction as F
from pathlib import Path
from xml.etree import ElementTree

from motion import initial, next_event, engage, q
from ring import render

HEADER = ('case,time,met,accepted,remaining,gap_D,brake_D,gap_X,brake_X,'
          'gap_Y,brake_Y,initial_X,initial_Y')


def example():
    rows = []
    for name in ('normal', 'miss', 'remove', 'reset', 'far', 'no_burst'):
        length = F(0) if name == 'no_burst' else F(3, 4)
        x, y = F(3, 2), F(15 if name == 'far' else 9, 4)
        state = initial(x, y)
        time = F(0)
        met = accepted = 1
        count = 0
        while time <= 45:
            remain, beads = state
            places = list(beads)+[(None, None, None)]*(3-len(beads))
            rows.append((name, q(time), met, accepted, q(remain),
                         *(q(v) if v is not None else '' for z in places for v in z[:2]),
                         *(q(z[2]) if z[2] is not None else '' for z in places[1:])))
            if not remain:
                break
            step, pre, met = next_event(state)
            time += step
            count += int(bool(met & 2))
            accepted = met
            if met & 2 and count == 3 and name != 'normal':
                accepted &= ~2
                if name == 'remove':
                    pre = pre[0], pre[1][:2]
                if name == 'reset':
                    pre = pre[0], (*pre[1][:2], (F(9, 2), 0, 0))
            state = engage(pre, accepted, length)
    return rows


def number(v):
    return f'{v/4:g}'


def chart(rows, trials):
    ink, muted = '#193043', '#465e6a'
    green, blue, red = '#006e59', '#3454a4', '#ab4026'
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="570" viewBox="0 0 1120 570">',
           '<title>失约后的两种位置与严格救回区间</title>',
           '<desc>甲降速后，Y 落后 1.5 时赶在到期前接上。落后 4.5 时和 X 一样迟到。右图按每一组实际结果着色。</desc>',
           '<rect width="1120" height="570" rx="18" fill="#f7f9fa"/>',
           '<g font-family="sans-serif">']

    def text(x, y, s, size=17, color=ink, bold=False, anchor='start'):
        doc.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}">{s}</text>')

    def line(x, y, a, b, color, width=1, style=''):
        doc.append(f'<path d="M{x} {y}L{a} {b}" stroke="{color}" stroke-width="{width}" fill="none" {style}/>')

    def dot(x, y, r, color):
        doc.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    text(32, 44, '一颗原本永远碰不到的珠，能不能及时赶上？', 26, bold=True)
    text(32, 82, '同一失约，只有 Y 的位置不同', 20, bold=True)
    text(32, 111, '从甲降速算起，横轴为时间，纵轴为落后距离。', 16, muted)
    line(604, 65, 604, 534, '#ced9de')
    traces = {(r[0], r[1]): r for r in rows}
    assert traces['miss', 108][4] == 8 and traces['miss', 111][3] == 4
    assert traces['far', 116][4] == traces['reset', 116][4] == 0
    assert traces['miss', 108][7] == 27 and traces['miss', 108][9] == 30
    for dist in [0, 1.5, 2.25, 3, 4.5]:
        y = 414-56*dist
        line(78, y, 545, y, '#dbe3e6')
        text(64, y+6, f'{dist:g}', 15, muted, anchor='end')
    for t in [0, 0.75, 1.5, 2, 2.25]:
        x = 78+200*t
        line(x, 414, x, 420, ink)
        text(x, 441, f'{t:g}', 15, muted, anchor='middle')
    line(78, 154, 78, 414, ink)
    line(78, 414, 545, 414, ink)
    line(478, 159, 478, 414, red, 2, 'stroke-dasharray="5 4"')
    text(478, 146, '到期', 16, red, True, 'middle')
    for gap, rate, color, title in [(4.5, 2, red, '远处的 Y'), (2.25, 1, blue, '失约的 X'),
                                    (1.5, 2, green, '实际的 Y')]:
        t = min(gap/rate, 2)
        y = 414-56*gap
        line(78, y, 78+200*t, 414-56*(gap-rate*t), color, 3)
        dot(78, y, 4, color)
        text(95, y-8, title, 16, color, True)
        if t == 2:
            line(478, 414-56*(gap-2*rate), 528, 414, color, 2, 'stroke-dasharray="3 4"')
    dot(228, 414, 6, green)
    text(238, 404, '接上', 16, green, True)
    text(32, 491, '实际的 Y 用 0.75 追上。远处的 Y 和 X 都要 2.25。', 17)
    text(32, 522, '蓝线按远处那一路计算。虚线是假定到期后仍能追赶。', 15, muted)
    text(633, 82, '哪些位置能严格救回？', 20, bold=True)
    text(633, 111, 'λ = 0.75，图中只画两次都能在 2 以内赶上的范围。', 15, muted)
    for n in range(5):
        x, y = 704+85*n, 414-62*n
        line(x, 166, x, 414, '#dbe3e6')
        line(704, y, 1044, y, '#dbe3e6')
        text(689, y+5, f'{n/2:g}', 15, muted, anchor='end')
        text(x, 439, f'{n/2:g}', 15, muted, anchor='middle')
    text(637, 146, 'z（Y 所需时间）', 15, muted)
    text(1081, 461, 'x（X 首次所需时间）', 15, muted, anchor='end')
    line(704, 414, 1044, 414, ink)
    line(704, 414, 704, 166, ink)
    chosen = [r for r in trials if r[0] == 3 and r[2]-r[1] <= 8]
    assert len(chosen) == 64 and sum(r[19] for r in chosen) == 21
    for r in chosen:
        x, y = 704+42.5*r[1], 414-31*(r[2]-r[1])
        color = '#aab7bf' if not r[19] else blue if r[25] < 0 else green
        dot(x, y, 6, color)
        if r[1:3] == (6, 9):
            doc.append(f'<circle cx="{x}" cy="{y}" r="11" stroke="{ink}" stroke-width="2" fill="none"/>')
    for x, color, label in [(644, '#aab7bf', '未严格救回'), (805, blue, '当场必要'), (936, green, '之后仍必要')]:
        dot(x, 487, 6, color)
        text(x+13, 493, label, 16)
    text(633, 523, '圈出的是左图这组。蓝点在恢复后还能换回 X。', 15, muted)
    doc.extend(['</g>', '</svg>'])
    svg = '\n'.join(doc)+'\n'
    ElementTree.fromstring(svg)
    return svg


if __name__ == '__main__':
    from audit import read
    rows = example()
    Path('example.csv').write_bytes(render(HEADER, rows).encode())
    Path('rescue.svg').write_bytes(chart(rows, list(read('repair'))).encode())
