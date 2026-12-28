"""The two branches of the smallest observed gridlock, drawn from scalar steps."""
from phases import scalar


def example():
    w, h = 1080, 544
    ink, red, green = '#172d42', '#b23822', '#08765f'
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        '<title>同一张三乘三盘面，禁入一轮或两轮</title>',
        '<desc>禁入左上格一轮后，移动数为五、四、三、六。连续禁入两轮后，移动数为五、三、一、零。</desc>',
        f'<rect width="{w}" height="{h}" fill="#f6f8fb"/>',
        '<g font-family="sans-serif">',
    ]

    def label(x, y, text, size=18, color=ink, weight=500, anchor='middle'):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
                     f'font-weight="{weight}" fill="{color}">{text}</text>')

    def tile(x, y, board, gate):
        for i, car in enumerate(board):
            r, c = divmod(i, 3)
            cx, cy = x+36*(c-1), y+36*(r-1)
            fill = '#ffe6e0' if gate and not i else '#ffffff'
            stroke = red if gate and not i else '#c9d3df'
            size = 3 if gate and not i else 1
            lines.append(f'<rect x="{cx-17}" y="{cy-17}" width="34" height="34" rx="5" '
                         f'fill="{fill}" stroke="{stroke}" stroke-width="{size}"/>')
            if car:
                color = '#1d569d' if car == 1 else '#703ea6'
                angle = 0 if car == 1 else 90
                lines.append(f'<path transform="translate({cx} {cy}) rotate({angle})" '
                             f'd="M-10 0 H10 M3 -7 L10 0 L3 7" stroke="{color}" fill="none" '
                             'stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>')

    label(32, 46, '同一格多禁一轮，六辆车就锁成了环', 28, ink, 700, 'start')
    label(32, 82, '每幅为轮初。红框格本轮禁止进入，原占车可离开。数字为该轮移动数。', 18, ink, 400, 'start')
    for i in range(4):
        label(246+185*i, 130, f'第 {i+1} 轮', 19, ink, 600)
    lines.append('<path d="M30 330 H1050" stroke="#d4deea"/>')
    for duration, y, color, outcome in [(1, 211, green, '恢复全速'), (2, 410, red, '永久全停')]:
        label(98, y+6, f'禁入 {duration} 轮', 21, ink, 600)
        b = tuple(map(int, '102021210'))
        for i in range(4):
            x = 246+185*i
            tile(x, y, b, i < duration)
            b, moved = scalar(3, b, 0 if i < duration else None)
            label(x, y+89, f'{moved} 步', 19, color if i == 3 else ink, 600)
            if i < 3:
                lines.append(f'<path d="M{x+78} {y} h29 l-7 -6 m7 6 l-7 6" '
                             'stroke="#8495a8" stroke-width="2" fill="none"/>')
        label(967, y+6, outcome, 22, color, 700)
    lines.append('</g></svg>')
    return ('\n'.join(lines)+'\n').encode()
