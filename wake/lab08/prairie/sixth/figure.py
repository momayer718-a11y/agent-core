"""Draw the seven-switch witness, using trajectories rather than a hand-filled grid."""
from carry import machine
from audit import send


def witness():
    graph, bits, order, rounds, _ = machine(2)
    traces = []
    for start in (0, 1):
        state, exit0 = send(graph, bits, start)
        assert not exit0
        track = []
        for _ in range(rounds):
            for v in order:
                state, out = send(graph, state, v)
                track.append(('LR'[out], 31 ^ (state & 31)))
        traces.append(track)
    assert [j+1 for j, (a, b) in enumerate(zip(*traces)) if a[0] != b[0]] == [49]
    return traces


def draw():
    x, y = witness()
    ink, muted, teal, orange = '#162c43', '#496278', '#006657', '#ae380e'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="682" viewBox="0 0 1040 682">',
           '<title>两机在第 49 件首次从不同门出站</title>',
           '<desc>每格上排为正常出口，下排为错投出口。每轮结束时两机数值相差一，最后一件从十五和十六分流。</desc>',
           '<rect width="1040" height="682" fill="#f7f9fc"/>',
           '<g font-family="PingFang SC, Microsoft YaHei, sans-serif">']

    def label(u, v, txt, size=20, color=ink, weight=500, align='middle'):
        out.append(f'<text x="{u}" y="{v}" text-anchor="{align}" fill="{color}" '
                   f'font-size="{size}" font-weight="{weight}">{txt}</text>')

    label(42, 54, '7 个开关，前 48 件出口完全相同', 32, ink, 700, 'start')
    label(42, 93, '每格上排为正常出口，下排为错投后的出口。第 0 件均从 L 出站。', 21, muted, 400, 'start')
    label(98, 146, '件号', 19, muted)
    label(900, 146, '轮末数值', 19, muted)
    for i, heading in enumerate(('B', 'A', '位 4', '位 3', '位 2', '位 1', '位 0')):
        label(219+86*i, 146, heading, 19, muted)
    for j in range(7):
        v = 161+62*j
        label(98, v+35, f'{7*j+1} – {7*j+7}', 21)
        for i in range(7):
            index = j*7+i
            u = 219+86*i
            a, b = x[index][0], y[index][0]
            fill, color = (('#ffe0cd', orange) if a != b else
                           ('#d4f0e9', teal) if a == 'R' else ('#e5ecf5', ink))
            out.append(f'<rect x="{u-40}" y="{v}" width="80" height="57" rx="7" fill="{fill}"/>')
            label(u, v+23, a, 20, color, 700)
            label(u, v+47, b, 20, color, 700)
        label(900, v+35, f'{x[index][1]}  /  {y[index][1]}', 23, orange if j == 6 else ink, 600)
    label(42, 641, '第 49 件回流后，正常机停在 15，从 L 出站。错投机进到 16，从 R 出站。', 22, orange, 600, 'start')
    return '\n'.join(out + ['</g></svg>', ''])


if __name__ == '__main__':
    print(draw(), end='')
